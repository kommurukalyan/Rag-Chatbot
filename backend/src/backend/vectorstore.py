import uuid

import chromadb

from .config import settings
from .llm import embed


class KnowledgeBase:
    def __init__(self):
        self._client = chromadb.PersistentClient(path=settings.chroma_dir)
        self._col = self._client.get_or_create_collection(
            name=settings.collection, metadata={"hnsw:space": "cosine"}
        )

    def count(self) -> int:
        return self._col.count()

    def add(self, chunks: list[str], source: str) -> int:
        if not chunks:
            return 0
        # nomic-embed-text expects task prefixes
        vectors = embed([f"search_document: {c}" for c in chunks])
        self._col.add(
            ids=[str(uuid.uuid4()) for _ in chunks],
            documents=chunks,
            embeddings=vectors,
            metadatas=[{"source": source, "chunk": i} for i in range(len(chunks))],
        )
        return len(chunks)

    def search(self, query: str, k: int | None = None) -> list[dict]:
        if self.count() == 0:
            return []
        k = k or settings.top_k
        vec = embed([f"search_query: {query}"])
        res = self._col.query(query_embeddings=vec, n_results=min(k, self.count()))
        docs = []
        for text, meta, dist in zip(
            res["documents"][0], res["metadatas"][0], res["distances"][0]
        ):
            docs.append({"text": text, "source": meta.get("source", "unknown"), "distance": dist})
        return docs


kb = KnowledgeBase()