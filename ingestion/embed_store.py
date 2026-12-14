import time

import chromadb
from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings

from config import NVIDIA_API_KEY, EMBED_MODEL, CHROMA_DB_PATH

embedder = NVIDIAEmbeddings(model=EMBED_MODEL, api_key=NVIDIA_API_KEY)

client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
collection = client.get_or_create_collection(
    name="drishti_docs",
    metadata={"hnsw:space": "cosine"},
)

BATCH_SIZE = 100
MAX_ATTEMPTS = 5


def embed_with_retry(batch: list[str]) -> list[list[float]]:
    """Embed one batch, waiting longer after each failed attempt."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return embedder.embed_documents(batch)
        except Exception as e:
            if attempt == MAX_ATTEMPTS:
                raise
            print(f"  ⚠ attempt {attempt} failed: {e}. Retrying...")
            time.sleep(5 * attempt)


def embed_and_store(chunks: list[dict]) -> None:
    """Embed chunks in batches and upsert them into Chroma with their metadata."""
    texts = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]

    # unique id per chunk: source doc + page + chunk index
    ids = [
        f"{m['source_doc']}_p{m['page_number']}_c{m['chunk_index']}"
        for m in metadatas
    ]

    print(f"Embedding {len(texts)} chunks in batches of {BATCH_SIZE}...")
    for start in range(0, len(texts), BATCH_SIZE):
        end = start + BATCH_SIZE
        vectors = embed_with_retry(texts[start:end])
        collection.upsert(
            ids=ids[start:end],
            embeddings=vectors,
            documents=texts[start:end],
            metadatas=metadatas[start:end],
        )
        print(f"  stored {min(end, len(texts))}/{len(texts)}")

    print(f"Done. Collection '{collection.name}' now has {collection.count()} chunks.")