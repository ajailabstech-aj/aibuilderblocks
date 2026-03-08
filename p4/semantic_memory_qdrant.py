from openai import OpenAI
from qdrant_client import QdrantClient
from qdrant_client.models import VectorParams, Distance, PointStruct


COLLECTION = "agent_memory"
VECTOR_SIZE = 1536


class SemanticMemory:

    def __init__(self, client: OpenAI):

        self.openai = client

        self.qdrant = QdrantClient(path="./vector_db")

        self._ensure_collection()

    def _ensure_collection(self):

        collections = self.qdrant.get_collections().collections

        if COLLECTION not in [c.name for c in collections]:

            self.qdrant.create_collection(
                collection_name=COLLECTION,
                vectors_config=VectorParams(
                    size=VECTOR_SIZE,
                    distance=Distance.COSINE
                )
            )

    def embed(self, text):

        response = self.openai.embeddings.create(
            model="text-embedding-3-small",
            input=text
        )

        return response.data[0].embedding

    def store(self, text, id):

        vector = self.embed(text)

        self.qdrant.upsert(
            collection_name=COLLECTION,
            points=[
                PointStruct(
                    id=id,
                    vector=vector,
                    payload={"text": text}
                )
            ]
        )

    def search(self, query, limit=3):

        vector = self.embed(query)

        results = self.qdrant.search(
            collection_name=COLLECTION,
            query_vector=vector,
            limit=limit
        )

        return [r.payload["text"] for r in results]