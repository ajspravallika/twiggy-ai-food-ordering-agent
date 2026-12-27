"""Maps the supplied dataset's fields to the names used by the app. Nothing is invented."""
import json
from pathlib import Path


def restaurant_doc(r: dict) -> dict:
    return {"_id": r["id"], "name": r["name"], "city": r["city"], "cuisines": [r["cuisine"]],
            "description": r["description"],  # untrusted: stored, never sent to a user or model
            "lat": r["lat"], "lon": r["lng"], "rating": r["rating"], "open_hours": r["open_hours"],
            "is_open": r["is_open"], "price_band": r["price_band"]}


def dish_doc(d: dict) -> dict:
    return {"_id": d["id"], "restaurant_id": d["restaurant_id"], "name": d["name"],
            "diet": d["veg_type"], "jain": d["jain_friendly"], "spice": d["spice_level"],
            "allergens": d.get("allergens"),  # None means unknown and is treated as unsafe
            "price": d["price"], "prep_minutes": d["prep_minutes"], "rating": d["rating"]}


def seed(store, data_dir) -> tuple[int, int]:
    """Safe to run repeatedly: documents are replaced by id."""
    data_dir = Path(data_dir)
    counts = []
    for coll, file, convert in (("restaurants", "restaurants.json", restaurant_doc),
                                ("dishes", "dishes.json", dish_doc)):
        rows = json.loads((data_dir / file).read_text(encoding="utf-8"))
        for row in rows:
            store.upsert(coll, convert(row))
        counts.append(len(rows))
    return tuple(counts)
