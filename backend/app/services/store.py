"""Tiny storage interface. MemoryStore is for tests; MongoStore is for Atlas."""
import copy
import threading


class MemoryStore:
    def __init__(self):
        self.data: dict[str, dict] = {}
        self.lock = threading.Lock()

    def insert(self, coll: str, doc: dict) -> None:
        with self.lock:
            table = self.data.setdefault(coll, {})
            if doc["_id"] in table:
                raise ValueError("duplicate _id")
            table[doc["_id"]] = copy.deepcopy(doc)

    def upsert(self, coll: str, doc: dict) -> None:
        with self.lock:
            self.data.setdefault(coll, {})[doc["_id"]] = copy.deepcopy(doc)

    def get(self, coll: str, _id: str):
        return copy.deepcopy(self.data.get(coll, {}).get(_id))

    def find(self, coll: str, **match):
        return [copy.deepcopy(d) for d in list(self.data.get(coll, {}).values())
                if all(d.get(k) == v for k, v in match.items())]

    def update_if(self, coll: str, _id: str, expected: dict, changes: dict) -> bool:
        """Atomic compare-and-set."""
        with self.lock:
            doc = self.data.get(coll, {}).get(_id)
            if doc is None or any(doc.get(k) != v for k, v in expected.items()):
                return False
            doc.update(copy.deepcopy(changes))
            return True


class MongoStore:
    """Needs the pymongo package. Not yet run against a real database."""

    def __init__(self, uri: str, name: str = "twiggy"):
        from pymongo import MongoClient
        self.db = MongoClient(uri)[name]
        self.db["dishes"].create_index("restaurant_id")
        self.db["orders"].create_index("user_id")

    def upsert(self, coll, doc):
        self.db[coll].replace_one({"_id": doc["_id"]}, dict(doc), upsert=True)

    def insert(self, coll, doc):
        self.db[coll].insert_one(dict(doc))

    def get(self, coll, _id):
        return self.db[coll].find_one({"_id": _id})

    def find(self, coll, **match):
        return list(self.db[coll].find(match))

    def update_if(self, coll, _id, expected, changes):
        result = self.db[coll].update_one({"_id": _id, **expected}, {"$set": changes})
        return result.matched_count == 1
