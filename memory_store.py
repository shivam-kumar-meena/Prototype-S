# memory_store.py — simple long-term semantic memory with ChromaDB
import os
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

MEM_DB_DIR = "memorydb"
MEM_COLLECTION = "convo_mem"

class MemoryStore:
    def __init__(self):
        os.makedirs(MEM_DB_DIR, exist_ok=True)
        self.client = chromadb.PersistentClient(path=MEM_DB_DIR, settings=Settings(allow_reset=True))
        try:
            self.col = self.client.get_collection(MEM_COLLECTION)
        except Exception:
            self.col = self.client.create_collection(MEM_COLLECTION, metadata={"hnsw:space":"cosine"})
        self.embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

    def remember(self, text: str, meta: dict | None = None):
        text = (text or "").strip()
        if not text:
            return
        emb = self.embedder.encode([text], convert_to_numpy=True).tolist()
        _id = f"mem_{self.count()+1}"
        self.col.add(documents=[text], embeddings=emb, metadatas=[meta or {}], ids=[_id])

    def recall(self, query: str, k: int = 3):
        if self.count() == 0:
            return []
        q = self.embedder.encode([query], convert_to_numpy=True)[0].tolist()
        res = self.col.query(query_embeddings=[q], n_results=k, include=["documents"])
        docs = res.get("documents", [[]])[0]
        return [d for d in docs if isinstance(d, str)]

    def count(self) -> int:
        try:
            return self.col.count()
        except Exception:
            return 0

    def wipe(self):
        try:
            self.client.delete_collection(MEM_COLLECTION)
        except Exception:
            pass
        self.col = self.client.create_collection(MEM_COLLECTION, metadata={"hnsw:space":"cosine"})
