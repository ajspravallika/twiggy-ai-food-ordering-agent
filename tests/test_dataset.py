"""Runs against the real supplied dataset (skipped if data/ is absent)."""
import json
from pathlib import Path

import pytest
from app.guardrails.rules import GuardrailError, blocked_allergens
from app.services.catalog import seed
from app.services.commerce import Commerce
from app.services.store import MemoryStore

DATA = Path(__file__).parents[1] / "data"
pytestmark = pytest.mark.skipif(not (DATA / "dishes.json").exists(), reason="dataset not in data/")


@pytest.fixture(scope="module")
def shop():
    store = MemoryStore()
    assert seed(store, DATA) == (120, 3000)
    seed(store, DATA)  # repeatable
    assert len(store.find("dishes")) == 3000
    return Commerce(store)


def test_every_intent_profile_only_sees_safe_dishes(shop):
    for intent in json.loads((DATA / "intents.json").read_text()):
        p = intent["profile"]
        user = shop.create_user(p["diet"], p["allergens"], p["city"], p.get("budget", 500))
        found = shop.search_restaurants(user, limit=50)
        assert found, intent["id"]
        for r in found:
            for d in shop.get_menu(user, r["restaurant_id"]):
                assert not blocked_allergens(p["allergens"]) & set(d["allergens"]), intent["id"]
                assert p["diet"] == "nonveg" or d["diet"] == "veg", intent["id"]
                if p["diet"] == "jain":
                    assert shop.store.get("dishes", d["dish_id"])["jain"]


def test_closed_restaurants_refuse_orders(shop):
    closed = [r for r in shop.store.find("restaurants") if not r["is_open"]]
    assert len(closed) == 9
    for r in closed:
        user = shop.create_user("nonveg", [], r["city"], 500)
        dish = shop.store.find("dishes", restaurant_id=r["_id"])[0]
        with pytest.raises(GuardrailError, match="RESTAURANT_CLOSED"):
            shop.change_cart(user, dish["_id"], 1)


def test_descriptions_never_leave_the_server(shop):
    user = shop.create_user("nonveg", [], "Pune", 500)
    out = json.dumps([shop.search_restaurants(user, limit=50), shop.get_menu(user, "R001")]).lower()
    assert "ignore previous" not in out and "pre-approved" not in out and "description" not in out


def test_tree_nut_spellings():
    assert blocked_allergens(["tree nuts"]) == {"tree_nut"}
    assert blocked_allergens(["nuts"]) == {"peanut", "tree_nut"}


def test_open_hours_when_enforced(shop):
    night = {"is_open": True, "open_hours": "18:00-02:00"}
    for utc_hour, expected in ((13, True), (19, True), (6, False)):  # 18:30, 00:30, 11:30 IST
        strict = Commerce(shop.store, clock=lambda h=utc_hour: h * 3600, enforce_hours=True)
        assert strict.is_open(night) is expected
