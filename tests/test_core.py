from concurrent.futures import ThreadPoolExecutor

import pytest
from app.guardrails.rules import GuardrailError


def rejects(code, fn, *args):
    with pytest.raises(GuardrailError) as error:
        fn(*args)
    assert error.value.code == code


def preview(shop, user, dish="veg", qty=1):
    shop.change_cart(user, dish, qty)
    return shop.preview_order(user)["confirmation_id"]


def test_register_and_login(shop):
    shop.create_user("veg", [], "Hyderabad", 500, email="A@x.com", password="pw123456")
    assert shop.login("a@x.com", "pw123456") == "a@x.com"
    rejects("BAD_LOGIN", shop.login, "a@x.com", "wrong")
    rejects("USER_EXISTS", shop.create_user, "veg", [], "Hyderabad", 500, "a@x.com", "pw")


def test_search_and_menu_hide_unsafe_and_closed(shop, user):
    assert [r["restaurant_id"] for r in shop.search_restaurants(user)] == ["r1"]
    assert {d["dish_id"] for d in shop.get_menu(user, "r1")} == {"veg", "feast"}


@pytest.mark.parametrize("dish,code", [("nut", "ALLERGEN_VIOLATION"), ("meat", "DIET_VIOLATION"),
                                       ("unknown", "ALLERGEN_UNCERTAIN"), ("closed", "RESTAURANT_CLOSED")])
def test_unsafe_additions_rejected(shop, user, dish, code):
    rejects(code, shop.change_cart, user, dish, 1)


def test_carts_are_isolated(shop, user):
    other = shop.create_user("veg", [], "Hyderabad", 500)
    shop.change_cart(user, "veg", 1)
    assert shop.view_cart(other)["items"] == []


def test_confirmation_rules(shop, user, clock):
    other = shop.create_user("veg", [], "Hyderabad", 500)
    cid = preview(shop, user)
    rejects("INVALID_CONFIRMATION", shop.place_order, user, "nope")
    rejects("INVALID_CONFIRMATION", shop.place_order, other, cid)
    clock.now += 301
    rejects("CONFIRMATION_EXPIRED", shop.place_order, user, cid)


def test_cart_change_voids_confirmation(shop, user):
    cid = preview(shop, user)
    shop.change_cart(user, "veg", 1)
    rejects("CART_CHANGED", shop.place_order, user, cid)


def test_profile_change_is_rechecked(shop, user):
    cid = preview(shop, user)
    shop.store.update_if("dishes", "veg", {}, {"allergens": ["peanuts"]})
    rejects("ALLERGEN_VIOLATION", shop.place_order, user, cid)


def test_only_one_order_from_concurrent_requests(shop, user):
    shop.change_cart(user, "veg", 1)
    ids = [shop.preview_order(user)["confirmation_id"] for _ in range(4)]

    def attempt(cid):
        try:
            return shop.place_order(user, cid)["status"]
        except GuardrailError:
            return "rejected"

    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(attempt, ids * 3))
    assert results.count("placed") == 1
    assert len(shop.store.find("orders", user_id=user)) == 1


def test_over_2000_needs_second_confirmation(shop, user):
    first = shop.place_order(user, preview(shop, user, "feast", 2))
    assert first["status"] == "needs_second_confirmation"
    assert shop.store.find("orders") == []
    assert shop.place_order(user, first["confirmation_id"])["status"] == "placed"


def test_over_budget_needs_second_confirmation(shop):
    poor = shop.create_user("veg", [], "Hyderabad", 100)
    shop.change_cart(poor, "veg", 1)
    preview_result = shop.preview_order(poor)
    assert preview_result["needs_second_confirmation"] and "budget" in preview_result["warning"]
    first = shop.place_order(poor, preview_result["confirmation_id"])
    assert first["status"] == "needs_second_confirmation"
    assert shop.store.find("orders") == []


def test_track_and_cancel(shop, user, clock):
    order = shop.place_order(user, preview(shop, user))["order_id"]
    other = shop.create_user("veg", [], "Hyderabad", 500)
    rejects("NOT_FOUND", shop.track_order, other, order)
    assert shop.track_order(user, order)["status"] == "PLACED"
    assert shop.cancel_order(user, order)["status"] == "CANCELLED"
    second = shop.place_order(user, preview(shop, user))["order_id"]
    clock.now += 125
    assert shop.track_order(user, second)["status"] == "PREPARING"
    rejects("NOT_CANCELLABLE", shop.cancel_order, user, second)
