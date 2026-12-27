import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "backend"))
from app.services.commerce import Commerce
from app.services.store import MemoryStore


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


def fixture_store():
    """Small TEST FIXTURES only. The app will be seeded from the supplied dataset."""
    store = MemoryStore()
    for rid, is_open in (("r1", True), ("r2", False)):
        store.insert("restaurants", {"_id": rid, "name": rid, "city": "Hyderabad", "cuisines": ["Test"],
                                     "rating": 4.0, "lat": 17.4, "lon": 78.4, "is_open": is_open})
    for did, rid, diet, allergens, price in (
            ("veg", "r1", "veg", [], 200), ("nut", "r1", "veg", ["peanuts"], 200),
            ("meat", "r1", "nonveg", [], 200), ("unknown", "r1", "veg", None, 200),
            ("closed", "r2", "veg", [], 200), ("feast", "r1", "veg", [], 1100)):
        store.insert("dishes", {"_id": did, "restaurant_id": rid, "name": did, "diet": diet, "jain": False,
                                "allergens": allergens, "price": price, "spice": "mild", "prep_minutes": 15})
    return store


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def shop(clock):
    return Commerce(fixture_store(), clock)


@pytest.fixture
def user(shop):
    return shop.create_user("veg", ["peanut"], "Hyderabad", 5000)
