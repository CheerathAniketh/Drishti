import chromadb
from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings

from config import NVIDIA_API_KEY, EMBED_MODEL, CHROMA_DB_PATH

embedder = NVIDIAEmbeddings(model=EMBED_MODEL, api_key=NVIDIA_API_KEY)

client = chromadb.PersistentClient(path=CHROMA_DB_PATH)
collection = client.get_or_create_collection(
    name="drishti_docs",
    metadata={"hnsw:space": "cosine"},
)


def embed_and_store(chunks: list[dict]) -> None:
    """Embed a list of chunks and store them in Chroma with their metadata."""
    texts = [c["text"] for c in chunks]
    metadatas = [c["metadata"] for c in chunks]

    # unique id per chunk: source doc + page + chunk index
    ids = [
        f"{m['source_doc']}_p{m['page_number']}_c{m['chunk_index']}"
        for m in metadatas
    ]

    print(f"Embedding {len(texts)} chunks...")
    vectors = embedder.embed_documents(texts)

    collection.add(
        ids=ids,
        embeddings=vectors,
        documents=texts,
        metadatas=metadatas,
    )
    print(f"Stored {len(texts)} chunks in Chroma collection '{collection.name}'")