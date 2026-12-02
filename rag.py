import os, uuid
import chromadb
from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
EMBED_MODEL = os.environ["EMBED_MODEL"]
_chroma = chromadb.Client()  # in-memory vector store


def embed(texts):
    vectors = []
    for t in texts:
        res = client.models.embed_content(model=EMBED_MODEL, contents=t)
        vectors.append(list(res.embeddings[0].values))
    return vectors


def build_index(text):
    """Chunk the dictionary (one line = one chunk), embed it, store it in Chroma."""
    chunks = [c.strip() for c in text.split("\n") if c.strip()]
    col = _chroma.create_collection(name="d" + uuid.uuid4().hex)
    col.add(
        ids=[str(i) for i in range(len(chunks))],
        documents=chunks,
        embeddings=embed(chunks),
    )
    return col


def retrieve(col, question, k=4):
    res = col.query(query_embeddings=embed([question]), n_results=min(k, col.count()))
    return res["documents"][0]