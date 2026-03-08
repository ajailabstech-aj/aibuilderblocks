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

ALLOWED_AGGREGATION_STAGES = {
    "$match",
    "$group",
    "$project",
    "$sort",
    "$limit",
    "$unwind",
    "$addFields",
    "$count",
}


def to_jsonable(value: Any) -> Any:
    return json.loads(json_util.dumps(value))


class MongoToolbox:

    def __init__(self, mongo_uri: str = MONGO_URI, db_name: str = DB_NAME):
        self.client = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)
        self.db = self.client[db_name]

    def ping(self):
        self.client.admin.command("ping")

    def close(self):
        self.client.close()

    def list_collections(self) -> dict[str, Any]:
        collections = []

        for name in sorted(self.db.list_collection_names()):
            collections.append(
                {
                    "name": name,
                    "document_count": self.db[name].count_documents({})
                }
            )

        return {
            "database": self.db.name,
            "collections": collections,
        }

    def describe_collection(self, collection_name: str, sample_size: int = 3) -> dict[str, Any]:
        self._require_collection(collection_name)

        collection = self.db[collection_name]
        safe_sample_size = max(1, min(sample_size, 5))

        count = collection.count_documents({})
        samples = list(collection.find({}, {"_id": 0}).limit(safe_sample_size))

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
                {
                    "name": field,
                    "sample_types": sorted(types),
                }
                for field, types in sorted(field_types.items())
            ],
            "sample_documents": to_jsonable(samples),
        }

    def query_database(
        self,
        collection_name: str,
        filter: dict[str, Any] | None = None,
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

    def aggregate_collection(
        self,
        collection_name: str,
        pipeline: list[dict[str, Any]],
        limit: int = 25,
    ) -> dict[str, Any]:
        self._require_collection(collection_name)
        self._validate_pipeline(pipeline)

        safe_limit = max(1, min(limit, 50))
        safe_pipeline = list(pipeline)

        if not any("$limit" in stage for stage in safe_pipeline):
            safe_pipeline.append({"$limit": safe_limit})

        documents = list(self.db[collection_name].aggregate(safe_pipeline))

        return {
            "collection": collection_name,
            "pipeline": safe_pipeline,
            "returned_count": len(documents),
            "documents": to_jsonable(documents),
        }

    def insert_document(
        self,
        collection_name: str,
        document: dict[str, Any],
    ) -> dict[str, Any]:
        self._require_collection(collection_name)

        clean_doc = {key: value for key, value in document.items() if key != "_id"}

        if not clean_doc:
            raise ValueError("Document is empty after removing _id.")

        result = self.db[collection_name].insert_one(clean_doc)

        return {
            "collection": collection_name,
            "inserted_id": str(result.inserted_id),
            "document": to_jsonable(clean_doc),
        }

    def get_database_overview(
        self,
        max_collections: int = 8,
        sample_size: int = 2,
        max_fields: int = 8,
    ) -> dict[str, Any]:
        overview = self.list_collections()
        summaries = []

        for collection in overview["collections"][:max(1, max_collections)]:
            description = self.describe_collection(collection["name"], sample_size=sample_size)
            summaries.append(
                {
                    "name": collection["name"],
                    "document_count": collection["document_count"],
                    "fields": [field["name"] for field in description["fields"][:max_fields]],
                }
            )

        return {
            "database": overview["database"],
            "collections": summaries,
        }

    def _require_collection(self, collection_name: str):
        if collection_name not in self.db.list_collection_names():
            raise ValueError(f"Unknown collection '{collection_name}'.")

    def _validate_filter(self, value: Any):
        if not isinstance(value, dict):
            raise ValueError("filter must be a JSON object.")
        self._walk_query(value)

    def _walk_query(self, value: Any):
        if isinstance(value, dict):
            for key, nested in value.items():
                if key.startswith("$") and key not in ALLOWED_QUERY_OPERATORS:
                    raise ValueError(f"Operator '{key}' is not allowed.")
                self._walk_query(nested)
            return

        if isinstance(value, list):
            for item in value:
                self._walk_query(item)

    def _validate_projection(self, projection: dict[str, int] | None):
        if projection is None:
            return

        if not isinstance(projection, dict):
            raise ValueError("projection must be a JSON object.")

        for field, include in projection.items():
            if not isinstance(field, str):
                raise ValueError("projection field must be string.")
            if include not in (0, 1):
                raise ValueError("projection values must be 0 or 1.")

    def _validate_sort(self, sort: dict[str, int] | None):
        if sort is None:
            return

        if not isinstance(sort, dict):
            raise ValueError("sort must be a JSON object.")

        for field, direction in sort.items():
            if not isinstance(field, str):
                raise ValueError("sort field must be string.")
            if direction not in (1, -1):
                raise ValueError("sort values must be 1 or -1.")

    def _validate_pipeline(self, pipeline: Any):
        if not isinstance(pipeline, list) or not pipeline:
            raise ValueError("pipeline must be a non-empty JSON array.")

        for stage in pipeline:
            if not isinstance(stage, dict) or len(stage) != 1:
                raise ValueError("Each pipeline stage must be a JSON object with one stage key.")

            stage_name, stage_value = next(iter(stage.items()))

            if stage_name not in ALLOWED_AGGREGATION_STAGES:
                raise ValueError(f"Aggregation stage '{stage_name}' is not allowed.")

            if stage_name == "$match":
                self._validate_filter(stage_value)
