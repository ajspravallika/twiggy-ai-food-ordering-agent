
"""All business rules live here. REST, MCP and Genie must call this class."""

import hashlib
import hmac
import json
import math
import secrets
import time
from datetime import datetime, timedelta, timezone

from app.guardrails.rules import (
    DIETS,
    HIGH_VALUE_LIMIT,
    GuardrailError,
    check_dish,
    is_safe,
)
from app.simulators.order_status import CANCELLABLE, status_of


CONFIRMATION_TTL = 300
SPEED_KMPH = 25
BASE_FEE, FEE_PER_KM = 20, 8
IST = timezone(timedelta(hours=5, minutes=30))


def fail(code, message):
    raise GuardrailError(code, message)


def distance_km(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin((p2 - p1) / 2) ** 2
        + math.cos(p1)
        * math.cos(p2)
        * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 2 * 6371 * math.asin(math.sqrt(a))


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    key = hashlib.scrypt(
        password.encode(), salt=salt, n=2**14, r=8, p=1
    )
    return f"{salt.hex()}${key.hex()}"


class Commerce:
    def __init__(self, store, clock=time.time, enforce_hours=False):
        self.store = store
        self.clock = clock
        self.enforce_hours = enforce_hours
        self._centroids = {}

    def is_open(self, r) -> bool:
        """The is_open flag always applies."""
        if not r.get("is_open"):
            return False

        if not self.enforce_hours or not r.get("open_hours"):
            return True

        start, end = r["open_hours"].split("-")
        now = datetime.fromtimestamp(
            self.clock(), IST
        ).strftime("%H:%M")

        return (
            start <= now < end
            if start < end
            else now >= start or now < end
        )

    # ---- users ----

    def create_user(
        self,
        diet,
        allergens,
        city,
        budget,
        email=None,
        password=None,
        address="",
        lat=None,
        lon=None,
    ) -> str:

        if diet not in DIETS:
            fail("BAD_PROFILE", f"diet must be one of {sorted(DIETS)}")

        if not isinstance(allergens, list) or not all(
            isinstance(a, str) for a in allergens
        ):
            fail("BAD_PROFILE", "allergens must be a list of strings")

        if not isinstance(budget, (int, float)) or budget <= 0:
            fail("BAD_PROFILE", "budget must be a positive number")

        if not isinstance(city, str) or not city.strip():
            fail("BAD_PROFILE", "city is required")

        user_id = email.strip().lower() if email else secrets.token_hex(12)

        try:
            self.store.insert(
                "users",
                {
                    "_id": user_id,
                    "diet": diet,
                    "allergens": allergens,
                    "city": city.strip(),
                    "budget": budget,
                    "address": address,
                    "lat": lat,
                    "lon": lon,
                    "password": hash_password(password) if password else None,
                },
            )
        except Exception:
            fail("USER_EXISTS", "That account already exists")

        self.store.insert(
            "carts",
            {"_id": user_id, "items": {}, "version": 0},
        )

        return user_id

    def login(self, email, password) -> str:
        user = self.store.get("users", email.strip().lower())

        if user and user["password"]:
            salt = bytes.fromhex(user["password"].split("$")[0])

            if hmac.compare_digest(
                hash_password(password, salt),
                user["password"],
            ):
                return user["_id"]

        fail("BAD_LOGIN", "Wrong email or password")

    def _user(self, user_id):
        return self.store.get("users", user_id) or fail(
            "UNKNOWN_USER", "User not found"
        )

    # ---- location and delivery ----

    def _location(self, user):
        if user.get("lat") is not None:
            return user["lat"], user["lon"]

        city = user["city"].lower()

        if city not in self._centroids:
            rows = [
                r
                for r in self.store.find("restaurants")
                if r["city"].lower() == city
            ]

            if not rows:
                fail(
                    "CITY_NOT_SERVED",
                    f"No restaurants in {user['city']}",
                )

            self._centroids[city] = (
                sum(r["lat"] for r in rows) / len(rows),
                sum(r["lon"] for r in rows) / len(rows),
            )

        return self._centroids[city]

    def _eta(self, user, restaurant, prep_minutes):
        km = distance_km(
            restaurant["lat"],
            restaurant["lon"],
            *self._location(user),
        )

        return round(prep_minutes + km / SPEED_KMPH * 60), km

    def _delivery_fee(self, user, restaurant):
        """Calculate the delivery fee for a restaurant."""
        _, km = self._eta(user, restaurant, 0)
        return round(BASE_FEE + FEE_PER_KM * km)

    def _effective_budget(self, user, requested_limit=None):
        """Use the stricter of the requested and profile budgets."""
        if requested_limit is None:
            return user["budget"]

        return min(user["budget"], requested_limit)

    # ---- catalogue ----

    def search_restaurants(
        self,
        user_id,
        cuisine=None,
        veg_only=False,
        max_price=None,
        min_rating=None,
        max_eta=None,
        open_only=True,
        limit=10,
        dish=None,
        min_spice=None,
    ):

        user = self._user(user_id)
        budget = self._effective_budget(user, max_price)
        results = []

        for r in self.store.find("restaurants"):

            if r["city"].lower() != user["city"].lower():
                continue

            if open_only and not self.is_open(r):
                continue

            if cuisine and cuisine.lower() not in [
                c.lower() for c in r["cuisines"]
            ]:
                continue

            if min_rating and r["rating"] < min_rating:
                continue

            delivery_fee = self._delivery_fee(user, r)

            dishes = [
                d
                for d in self.store.find(
                    "dishes", restaurant_id=r["_id"]
                )
                if is_safe(user, d)
                and (not veg_only or d["diet"] == "veg")
                and (
                    budget is None
                    or d["price"] + delivery_fee <= budget
                )
                and (
                    not dish
                    or dish.lower() in d["name"].lower()
                )
                and (
                    min_spice is None
                    or d.get("spice", 0) >= min_spice
                )
            ]

            if not dishes:
                continue

            eta = min(
                self._eta(user, r, d["prep_minutes"])[0]
                for d in dishes
            )

            if max_eta and eta > max_eta:
                continue

            results.append(
                {
                    "restaurant_id": r["_id"],
                    "name": r["name"],
                    "cuisines": r["cuisines"],
                    "rating": r["rating"],
                    "is_open": self.is_open(r),
                    "eta_minutes": eta,
                    "safe_dishes": len(dishes),
                    "matches": [
                        self._dish_view(user, r, d)
                        for d in sorted(
                            dishes,
                            key=lambda d: (
                                -d.get("rating", 0),
                                d["price"],
                            ),
                        )[:3]
                    ],
                }
            )

        results.sort(
            key=lambda x: (-x["rating"], x["eta_minutes"])
        )

        return results[:limit]

    def _dish_view(self, user, r, d):
        return {
            "dish_id": d["_id"],
            "name": d["name"],
            "price": d["price"],
            "diet": d["diet"],
            "spice": d.get("spice"),
            "allergens": d.get("allergens"),
            "eta_minutes": self._eta(
                user, r, d["prep_minutes"]
            )[0],
        }

    def _restaurant(self, restaurant_id):
        return self.store.get(
            "restaurants", restaurant_id
        ) or fail("NOT_FOUND", "No such restaurant")

    def get_menu(
        self,
        user_id,
        restaurant_id,
        max_price=None,
        spice=None,
    ):

        user = self._user(user_id)
        r = self._restaurant(restaurant_id)

        budget = self._effective_budget(user, max_price)
        delivery_fee = self._delivery_fee(user, r)

        return [
            self._dish_view(user, r, d)
            for d in self.store.find(
                "dishes", restaurant_id=restaurant_id
            )
            if is_safe(user, d)
            and (
                budget is None
                or d["price"] + delivery_fee <= budget
            )
            and (
                spice is None
                or d.get("spice") == spice
            )
        ]

    def get_dish(self, user_id, dish_id):
        user = self._user(user_id)

        d = self.store.get(
            "dishes", dish_id
        ) or fail("NOT_FOUND", "No such dish")

        r = self._restaurant(d["restaurant_id"])

        return {
            **self._dish_view(user, r, d),
            "restaurant_id": r["_id"],
            "restaurant_name": r["name"],
            "safe_for_you": is_safe(user, d),
            "is_open": self.is_open(r),
            "rating": d.get("rating"),
        }

    def search_dishes(
        self,
        user_id,
        q="",
        max_price=None,
        spice=None,
        diet=None,
        limit=30,
    ):

        user = self._user(user_id)
        budget = self._effective_budget(user, max_price)
        out = []

        for r in self.store.find("restaurants"):

            if (
                r["city"].lower() != user["city"].lower()
                or not self.is_open(r)
            ):
                continue

            delivery_fee = self._delivery_fee(user, r)

            out += [
                {
                    **self._dish_view(user, r, d),
                    "restaurant_id": r["_id"],
                    "restaurant_name": r["name"],
                }
                for d in self.store.find(
                    "dishes", restaurant_id=r["_id"]
                )
                if is_safe(user, d)
                and q.lower() in d["name"].lower()
                and (
                    budget is None
                    or d["price"] + delivery_fee <= budget
                )
                and (
                    spice is None
                    or d.get("spice") == spice
                )
                and (
                    diet is None
                    or d["diet"] == diet
                )
            ]

        return sorted(
            out,
            key=lambda d: (d["price"], d["eta_minutes"]),
        )[:limit]

    # ---- profile and history ----

    def get_profile(self, user_id):
        user = self._user(user_id)

        return {
            k: user.get(k)
            for k in (
                "diet",
                "allergens",
                "city",
                "budget",
                "address",
                "lat",
                "lon",
            )
        }

    def update_profile(self, user_id, changes: dict):
        current = self.get_profile(user_id)
        merged = {**current, **changes}

        if set(changes) - set(current):
            fail("BAD_PROFILE", "Unknown profile field")

        if (
            merged["diet"] not in DIETS
            or not merged["city"]
            or not merged["budget"] > 0
        ):
            fail("BAD_PROFILE", "Invalid diet, city or budget")

        if (merged["lat"] is None) != (merged["lon"] is None):
            fail("BAD_PROFILE", "Give both lat and lon, or neither")

        self.store.update_if("users", user_id, {}, changes)

        return self.get_profile(user_id)

    def list_orders(self, user_id):
        orders = sorted(
            self.store.find("orders", user_id=user_id),
            key=lambda o: -o["created_at"],
        )

        return [
            {
                **self.track_order(user_id, o["_id"]),
                "restaurant_name": o["cart"]["restaurant_name"],
                "items": o["cart"]["items"],
            }
            for o in orders
        ]

    # ---- cart ----

    def change_cart(self, user_id, dish_id, quantity):
        """Quantity is a change: positive adds, negative reduces or removes."""

        user = self._user(user_id)
        cart = self.store.get("carts", user_id)
        items = cart["items"]

        new_qty = items.get(dish_id, 0) + quantity

        if quantity > 0:
            dish = self.store.get(
                "dishes", dish_id
            ) or fail("NOT_FOUND", "No such dish")

            check_dish(user, dish)

            r = self.store.get(
                "restaurants", dish["restaurant_id"]
            )

            if not self.is_open(r):
                fail(
                    "RESTAURANT_CLOSED",
                    f"{r['name']} is closed",
                )

            if any(
                self.store.get("dishes", i)["restaurant_id"]
                != r["_id"]
                for i in items
            ):
                fail(
                    "ONE_RESTAURANT",
                    "Cart already has dishes from another restaurant",
                )

            if new_qty > 20:
                fail("BAD_QUANTITY", "Maximum 20 of one dish")

        elif dish_id not in items:
            fail("NOT_IN_CART", "That dish is not in the cart")

        if new_qty > 0:
            items[dish_id] = new_qty
        else:
            items.pop(dish_id, None)

        if not self.store.update_if(
            "carts",
            user_id,
            {"version": cart["version"]},
            {
                "items": items,
                "version": cart["version"] + 1,
            },
        ):
            fail(
                "CART_BUSY",
                "Cart changed at the same time, please retry",
            )

        return self.view_cart(user_id)

    def view_cart(self, user_id):
        user = self._user(user_id)
        items = self.store.get("carts", user_id)["items"]

        lines = []
        subtotal = 0
        prep = 0
        restaurant = None

        for dish_id, qty in sorted(items.items()):
            d = self.store.get(
                "dishes", dish_id
            ) or fail(
                "NOT_FOUND",
                "A cart dish no longer exists",
            )

            restaurant = self.store.get(
                "restaurants", d["restaurant_id"]
            )

            subtotal += d["price"] * qty
            prep = max(prep, d["prep_minutes"])

            lines.append(
                {
                    "dish_id": dish_id,
                    "name": d["name"],
                    "quantity": qty,
                    "unit_price": d["price"],
                    "line_total": d["price"] * qty,
                }
            )

        fee, eta = 0, None

        if restaurant:
            eta, km = self._eta(user, restaurant, prep)
            fee = round(BASE_FEE + FEE_PER_KM * km)

        return {
            "restaurant_id": (
                restaurant["_id"] if restaurant else None
            ),
            "restaurant_name": (
                restaurant["name"] if restaurant else None
            ),
            "items": lines,
            "subtotal": subtotal,
            "delivery_fee": fee,
            "total": subtotal + fee,
            "eta_minutes": eta,
        }

    # ---- confirmation and orders ----

    def _validate(self, user_id):
        """Re-check everything against current data and return the cart."""

        user = self._user(user_id)
        cart = self.view_cart(user_id)

        if not cart["items"]:
            fail("EMPTY_CART", "Cart is empty")

        for line in cart["items"]:
            check_dish(
                user,
                self.store.get("dishes", line["dish_id"]),
            )

        if not self.is_open(
            self.store.get(
                "restaurants", cart["restaurant_id"]
            )
        ):
            fail("RESTAURANT_CLOSED", "Restaurant is closed")

        return cart

    @staticmethod
    def _fingerprint(cart):
        keys = (
            "restaurant_id",
            "items",
            "subtotal",
            "delivery_fee",
            "total",
        )

        return hashlib.sha256(
            json.dumps(
                {k: cart[k] for k in keys},
                sort_keys=True,
            ).encode()
        ).hexdigest()

    def _issue(self, user_id, cart, stage):
        cid = secrets.token_urlsafe(24)

        self.store.insert(
            "confirmations",
            {
                "_id": cid,
                "user_id": user_id,
                "fingerprint": self._fingerprint(cart),
                "cart_version": self.store.get(
                    "carts", user_id
                )["version"],
                "expires_at": self.clock() + CONFIRMATION_TTL,
                "used": False,
                "stage": stage,
            },
        )

        return cid

    def _extra_confirmation_reason(self, user_id, cart):
        budget = self._user(user_id)["budget"]
        reasons = []

        if cart["total"] > HIGH_VALUE_LIMIT:
            reasons.append(f"it is over ₹{HIGH_VALUE_LIMIT}")

        if cart["total"] > budget:
            reasons.append(
                f"it is over your budget of ₹{budget:g}"
            )

        return " and ".join(reasons)

    def preview_order(self, user_id):
        cart = self._validate(user_id)
        reason = self._extra_confirmation_reason(user_id, cart)

        return {
            "confirmation_id": self._issue(user_id, cart, 1),
            "order": cart,
            "expires_in_seconds": CONFIRMATION_TTL,
            "needs_second_confirmation": bool(reason),
            "warning": reason or None,
        }

    def place_order(self, user_id, confirmation_id):
        c = self.store.get("confirmations", confirmation_id)

        if not c or c["user_id"] != user_id:
            fail(
                "INVALID_CONFIRMATION",
                "Unknown confirmation ID",
            )

        if c["used"]:
            fail(
                "CONFIRMATION_USED",
                "This confirmation was already used",
            )

        if self.clock() >= c["expires_at"]:
            fail(
                "CONFIRMATION_EXPIRED",
                "Preview the order again",
            )

        version = self.store.get(
            "carts", user_id
        )["version"]

        if version != c["cart_version"]:
            fail(
                "CART_CHANGED",
                "Cart changed after the preview",
            )

        cart = self._validate(user_id)

        if self._fingerprint(cart) != c["fingerprint"]:
            fail(
                "CART_CHANGED",
                "Price or cart changed after the preview",
            )

        if not self.store.update_if(
            "confirmations",
            confirmation_id,
            {"used": False},
            {"used": True},
        ):
            fail(
                "CONFIRMATION_USED",
                "This confirmation was already used",
            )

        reason = self._extra_confirmation_reason(user_id, cart)

        if reason and c["stage"] == 1:
            return {
                "status": "needs_second_confirmation",
                "order_id": None,
                "total": cart["total"],
                "confirmation_id": self._issue(
                    user_id, cart, 2
                ),
                "message": (
                    f"Not placed yet: {reason}. "
                    "Ask the user to confirm again."
                ),
            }

        if not self.store.update_if(
            "carts",
            user_id,
            {"version": version},
            {
                "items": {},
                "version": version + 1,
            },
        ):
            fail(
                "CART_CHANGED",
                "Cart was already ordered or changed",
            )

        order_id = "ord_" + secrets.token_hex(8)

        self.store.insert(
            "orders",
            {
                "_id": order_id,
                "user_id": user_id,
                "cart": cart,
                "created_at": self.clock(),
                "cancelled": False,
            },
        )

        return {
            "status": "placed",
            "order_id": order_id,
            "total": cart["total"],
            "confirmation_id": None,
            "message": "Order placed",
        }

    def _order(self, user_id, order_id):
        order = self.store.get("orders", order_id)

        if not order or order["user_id"] != user_id:
            fail("NOT_FOUND", "No such order")

        return order

    def track_order(self, user_id, order_id):
        order = self._order(user_id, order_id)

        return {
            "order_id": order_id,
            "status": status_of(order, self.clock()),
            "total": order["cart"]["total"],
        }

    def cancel_order(self, user_id, order_id):
        order = self._order(user_id, order_id)

        if status_of(order, self.clock()) not in CANCELLABLE:
            fail(
                "NOT_CANCELLABLE",
                "Order can no longer be cancelled",
            )

        self.store.update_if(
            "orders",
            order_id,
            {"cancelled": False},
            {"cancelled": True},
        )

        return self.track_order(user_id, order_id)
