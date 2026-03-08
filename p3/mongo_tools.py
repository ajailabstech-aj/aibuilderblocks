from __future__ import annotations

import json
import os
from typing import Any

from bson import json_util
from pymongo import MongoClient

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("MONGO_DB_NAME", "novatech")
ALLOWED_QUERY_OPERATORS = {
    "$and",
    "$or",
    "$eq",
    "$ne",
    "$gt",
    "$gte",
    "$lt",
    "$lte",
    "$in",
    "$nin",
    "$exists",
    "$regex",
    "$elemMatch",
}

def to_jsonable(value: Any) -> Any:
    return json.loads(json_util.dumps(value))

class MongoToolbox:
    def __init__(self, mongo_uri: str = MONGO_URI, db_name: str = DB_NAME) -> None:
        self.client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        self.db = self.client[db_name]

    def ping(self) -> None:
        self.client.admin.command("ping")

    def close(self) -> None:
        self.client.close()

    def list_collections(self) -> dict[str, Any]:
        collections = []
        for name in sorted(self.db.list_collection_names()):
            collections.append(
                {
                    "name": name,
                    "document_count": self.db[name].count_documents({}),
                }
            )
        return {"database": self.db.name, "collections": collections}

    def describe_collection(self, collection_name: str, sample_size: int = 3) -> dict[str, Any]:
        self._require_collection(collection_name)
        collection = self.db[collection_name]
        count = collection.count_documents({})
        samples = list(collection.find({}, {"_id": 0}).limit(max(1, min(sample_size, 5))))

        field_types: dict[str, list[str]] = {}
        for doc in samples:
            for field, value in doc.items():
                field_types.setdefault(field, [])
                value_type = type(value).__name__
                if value_type not in field_types[field]:
                    field_types[field].append(value_type)

        return {
            "collection": collection_name,
            "document_count": count,
            "fields": [
                {"name": field, "sample_types": sorted(types)}
                for field, types in sorted(field_types.items())
            ],
            "sample_documents": to_jsonable(samples),
        }

    def query_database(
        self,
        collection_name: str,
        filter: dict[str, Any] | None = None,  # Renamed: match MongoDB terminology so the LLM never guesses wrong
        projection: dict[str, int] | None = None,
        sort: dict[str, int] | None = None,
        limit: int = 10,
    ) -> dict[str, Any]:
        self._require_collection(collection_name)
        safe_filter = filter or {}
        safe_projection = projection or None
        safe_sort = sort or None
        safe_limit = max(1, min(limit, 25))

        self._validate_filter(safe_filter)
        self._validate_projection(safe_projection)
        self._validate_sort(safe_sort)

        cursor = self.db[collection_name].find(safe_filter, safe_projection)
        if safe_sort:
            cursor = cursor.sort(list(safe_sort.items()))
        documents = list(cursor.limit(safe_limit))

        return {
            "collection": collection_name,
            "limit": safe_limit,
            "returned_count": len(documents),
            "documents": to_jsonable(documents),
        }

    def insert_document(
        self,
        collection_name: str,
        document: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Insert a single document into a collection.

        WHY this method doesn't ask for confirmation:
        Tools should be pure functions — they do one thing.
        The confirmation step happens in chatbot.py's execute_tool(),
        which is the right place for user interaction logic.
        Keeping tools and UI separate makes both easier to test.
        """
        self._require_collection(collection_name)

        # Safety: never let the LLM set _id — let MongoDB generate it
        clean_doc = {k: v for k, v in document.items() if k != "_id"}

        if not clean_doc:
            raise ValueError("Document is empty after removing _id.")

        result = self.db[collection_name].insert_one(clean_doc)

        return {
            "collection": collection_name,
            "inserted_id": str(result.inserted_id),
            "document": to_jsonable(clean_doc),
        }

    def _require_collection(self, collection_name: str) -> None:
        if collection_name not in self.db.list_collection_names():
            raise ValueError(f"Unknown collection '{collection_name}'.")

    def _validate_filter(self, value: Any) -> None:
        if not isinstance(value, dict):
            raise ValueError("filter must be a JSON object.")
        self._walk_query(value)

    def _walk_query(self, value: Any) -> None:
        if isinstance(value, dict):
            for key, nested in value.items():
                if key.startswith("$") and key not in ALLOWED_QUERY_OPERATORS:
                    raise ValueError(f"Operator '{key}' is not allowed.")
                self._walk_query(nested)
            return
        if isinstance(value, list):
            for item in value:
                self._walk_query(item)

    def _validate_projection(self, projection: dict[str, int] | None) -> None:
        if projection is None:
            return
        if not isinstance(projection, dict):
            raise ValueError("projection must be a JSON object.")
        for field, include in projection.items():
            if not isinstance(field, str) or not isinstance(include, int):
                raise ValueError("projection fields must map to 0 or 1.")
            if include not in (0, 1):
                raise ValueError("projection values must be 0 or 1.")

    def _validate_sort(self, sort: dict[str, int] | None) -> None:
        if sort is None:
            return
        if not isinstance(sort, dict):
            raise ValueError("sort must be a JSON object.")
        for field, direction in sort.items():
            if not isinstance(field, str) or direction not in (1, -1):
                raise ValueError("sort fields must map to 1 or -1.")