from __future__ import annotations

import unittest
from types import SimpleNamespace

from bson import ObjectId

from mongo_tools import MongoToolbox, to_jsonable


class FakeCursor:
    def __init__(self, documents):
        self._documents = list(documents)

    def sort(self, items):
        for field, direction in reversed(items):
            reverse = direction == -1
            self._documents.sort(key=lambda doc: doc.get(field), reverse=reverse)
        return self

    def limit(self, amount):
        return self._documents[:amount]


class FakeCollection:
    def __init__(self, documents):
        self._documents = list(documents)

    def count_documents(self, _filter):
        return len(self._documents)

    def find(self, _filter, projection=None):
        documents = list(self._documents)

        if projection:
            include_id = projection.get("_id", 1) != 0
            projected = []

            for doc in documents:
                item = {}
                for key, value in doc.items():
                    if key == "_id" and not include_id:
                        continue
                    item[key] = value
                projected.append(item)

            documents = projected

        return FakeCursor(documents)

    def aggregate(self, pipeline):
        documents = list(self._documents)

        for stage in pipeline:
            name, value = next(iter(stage.items()))

            if name == "$sort":
                for field, direction in reversed(list(value.items())):
                    documents.sort(key=lambda doc: doc.get(field), reverse=direction == -1)

            if name == "$limit":
                documents = documents[:value]

        return documents

    def insert_one(self, document):
        self._documents.append(document)
        return SimpleNamespace(inserted_id=ObjectId())


class FakeDatabase:
    def __init__(self, collections):
        self._collections = collections
        self.name = "novatech"

    def list_collection_names(self):
        return list(self._collections.keys())

    def __getitem__(self, name):
        return self._collections[name]


class MongoToolsTests(unittest.TestCase):
    def make_toolbox(self):
        toolbox = MongoToolbox.__new__(MongoToolbox)
        toolbox.db = FakeDatabase(
            {
                "sales": FakeCollection(
                    [
                        {"_id": ObjectId(), "date": "2026-01", "revenue": 100, "region": "north"},
                        {"_id": ObjectId(), "date": "2026-02", "revenue": 120, "region": "north"},
                    ]
                ),
                "employees": FakeCollection(
                    [
                        {"_id": ObjectId(), "name": "Asha", "salary": 100000},
                    ]
                ),
            }
        )
        return toolbox

    def test_to_jsonable_converts_object_id(self):
        result = to_jsonable({"_id": ObjectId()})
        self.assertIsInstance(result["_id"], dict)
        self.assertIn("$oid", result["_id"])

    def test_query_database_returns_json_safe_documents(self):
        toolbox = self.make_toolbox()

        result = toolbox.query_database("sales", limit=2)

        self.assertEqual(result["collection"], "sales")
        self.assertEqual(result["returned_count"], 2)
        self.assertIn("$oid", result["documents"][0]["_id"])

    def test_describe_collection_returns_fields_and_samples(self):
        toolbox = self.make_toolbox()

        result = toolbox.describe_collection("sales", sample_size=2)

        self.assertEqual(result["collection"], "sales")
        self.assertEqual(result["document_count"], 2)
        self.assertNotIn("_id", result["sample_documents"][0])
        self.assertIn({"name": "revenue", "sample_types": ["int"]}, result["fields"])

    def test_aggregate_collection_appends_limit(self):
        toolbox = self.make_toolbox()

        result = toolbox.aggregate_collection(
            "sales",
            pipeline=[{"$sort": {"revenue": -1}}],
            limit=1,
        )

        self.assertEqual(result["returned_count"], 1)
        self.assertEqual(result["documents"][0]["revenue"], 120)
        self.assertEqual(result["pipeline"][-1], {"$limit": 1})

    def test_get_database_overview_returns_concise_schema_snapshot(self):
        toolbox = self.make_toolbox()

        result = toolbox.get_database_overview(max_collections=2, sample_size=1, max_fields=2)

        self.assertEqual(result["database"], "novatech")
        self.assertEqual(len(result["collections"]), 2)
        self.assertIn("fields", result["collections"][0])


if __name__ == "__main__":
    unittest.main()
