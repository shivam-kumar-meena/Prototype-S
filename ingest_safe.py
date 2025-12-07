import os
import glob
import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
from pypdf import PdfReader

DATA_DIR = "data"
DB_DIR = "vectordb"
COLLECTION = "college_docs"

def read_txt(p: str) -> str:
    try:
        return open(p, "r", encoding="utf-8", errors="ignore").read()
    except Exception:
        return ""

def read_pdf(p: str) -> str:
    try:
        r = PdfReader(p)
        parts = []
        for pg in r.pages:
            t = (pg.extract_text() or "").strip()
            if t:
                parts.append(t)
        return "\n\n".join(parts)
    except Exception:
        return ""

def make_chunks(text: str, n: int = 500):
    text = (text or "").strip()
    if not text:
        return []
    ch = [text[i:i+n].strip() for i in range(0, len(text), n)]
    return [c for c in ch if c]

def main():
    os.makedirs(DB_DIR, exist_ok=True)
    cli = chromadb.PersistentClient(path=DB_DIR, settings=Settings(allow_reset=True))

    # fresh collection
    try:
        for c in cli.list_collections():
            if c.name == COLLECTION:
                cli.delete_collection(COLLECTION)
    except Exception:
        pass

    col = cli.create_collection(COLLECTION, metadata={"hnsw:space": "cosine"})
    emb = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")

    files = glob.glob(os.path.join(DATA_DIR, "*.txt")) + glob.glob(os.path.join(DATA_DIR, "*.pdf"))
    if not files:
        print(f"⚠️ Put TXT/PDF files in ./{DATA_DIR} and run again.")
        return

    total = 0
    idx = 0
    for p in files:
        print("Indexing:", os.path.basename(p))
        text = read_pdf(p) if p.lower().endswith(".pdf") else read_txt(p)
        ch = make_chunks(text, 500)
        if not ch:
            print("  ↪ skip (no text)"); continue
        embs = emb.encode(ch, convert_to_numpy=True).tolist()
        ids = [f"doc_{idx+i}" for i in range(len(ch))]
        metas = [{"source": os.path.basename(p)} for _ in ch]
        col.add(documents=ch, embeddings=embs, metadatas=metas, ids=ids)
        total += len(ch); idx += len(ch)
        print(f"  ✓ added {len(ch)} chunks")

    print(f"✅ Indexed {total} chunks into {DB_DIR}")

if __name__ == "__main__":
    main()

