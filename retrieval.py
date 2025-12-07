import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

DB_DIR = "vectordb"
COLLECTION = "college_docs"

class Retriever:
    def __init__(self, k: int = 5):
        self.client = chromadb.PersistentClient(path=DB_DIR, settings=Settings(allow_reset=True))
        self.col = self.client.get_collection(COLLECTION)
        self.embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        self.k = k

    def query(self, question: str):
        q = self.embedder.encode([question], convert_to_numpy=True)[0].tolist()
        res = self.col.query(
            query_embeddings=[q],
            n_results=self.k,
            include=["documents", "metadatas", "distances"],
        )
        docs = res.get("documents", [[]])[0]
        metas = res.get("metadatas", [[]])[0]
        dists = res.get("distances", [[]])[0]
        return list(zip(docs, metas, dists))
