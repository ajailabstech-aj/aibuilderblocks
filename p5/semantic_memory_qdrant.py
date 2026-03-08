from __future__ import annotations

import uuid
from typing import Any

from openai import OpenAI
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams


COLLECTION_NAME = "agent_memory"
VECTOR_SIZE = 1536
EMBEDDING_MODEL = "text-embedding-3-small"


class SemanticMemory:

    def __init__(self, client: OpenAI, path: str = "./vector_db"):
        self.client = client
        self.qdrant = QdrantClient(path=path)
        self._ensure_collection()

    def _ensure_collection(self):
        collections = self.qdrant.get_collections().collections
        names = [collection.name for collection in collections]

        if COLLECTION_NAME not in names:
            self.qdrant.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
            )

    def _usage_dict(self, response) -> dict[str, int]:
        usage = getattr(response, "usage", None)

        if usage is None:
            return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}

        prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
        completion_tokens = getattr(usage, "completion_tokens", 0) or 0
        total_tokens = getattr(usage, "total_tokens", prompt_tokens + completion_tokens) or 0

        return {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": total_tokens,
        }

    def embed_with_usage(self, text: str) -> tuple[list[float], dict[str, int]]:
        response = self.client.embeddings.create(model=EMBEDDING_MODEL, input=text)
        return response.data[0].embedding, self._usage_dict(response)

    def embed(self, text: str) -> list[float]:
        embedding, _usage = self.embed_with_usage(text)
        return embedding

    def store(
        self,
        text: str,
        memory_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        result = self.store_with_usage(text=text, memory_id=memory_id, metadata=metadata)
        return str(result["id"])

    def store_with_usage(
        self,
        text: str,
        memory_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        point_id = memory_id or str(uuid.uuid4())
        payload = {"text": text}

        if metadata:
            payload.update(metadata)

        vector, usage = self.embed_with_usage(text)

        self.qdrant.upsert(
            collection_name=COLLECTION_NAME,
            points=[
                PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload,
                )
            ],
        )

        return {"id": point_id, "usage": usage}

    def search(self, query: str, limit: int = 3, min_score: float = 0.35) -> list[str]:
        result = self.search_with_usage(query=query, limit=limit, min_score=min_score)
        return list(result["memories"])

    def search_with_usage(
        self,
        query: str,
        limit: int = 3,
        min_score: float = 0.35,
    ) -> dict[str, Any]:
        vector, usage = self.embed_with_usage(query)
        results = self.qdrant.query_points(
            collection_name=COLLECTION_NAME,
            query=vector,
            limit=limit,
        )

        memories: list[str] = []
        seen: set[str] = set()

        for point in results.points:
            if not point.payload or "text" not in point.payload:
                continue

            score = getattr(point, "score", None)

            if score is not None and score < min_score:
                continue

            text = str(point.payload["text"])

            if text in seen:
                continue

            seen.add(text)
            memories.append(text)

        return {"memories": memories, "usage": usage}

    def count(self) -> int:
        info = self.qdrant.get_collection(COLLECTION_NAME)
        return info.points_count or 0

    def close(self):
        self.qdrant.close()
