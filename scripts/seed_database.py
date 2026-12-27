"""Usage: MONGODB_URI=... python scripts/seed_database.py [folder with the dataset JSON files]"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.services.catalog import seed
from app.services.store import MongoStore

folder = sys.argv[1] if len(sys.argv) > 1 else ROOT / "data"
restaurants, dishes = seed(MongoStore(os.environ["MONGODB_URI"]), folder)
print(f"Seeded {restaurants} restaurants and {dishes} dishes")
