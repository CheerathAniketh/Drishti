import requests
from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings

from config import NVIDIA_API_KEY, EMBED_MODEL, RERANK_MODEL
from ingestion.embed_store import collection

embedder = NVIDIAEmbeddings(model=EMBED_MODEL, api_key=NVIDIA_API_KEY)

RERANK_URL = "https://ai.api.nvidia.com/v1/retrieval/nvidia/nemotron-3.5-rerank-8b/reranking"

RERANK_MODEL_NAME = "nvidia/nemotron-3.5-rerank-8b"

def rerank(question: str, candidates: list[dict]) -> list[dict]:
    """Rerank candidate chunks against the question using Nemotron 3.5 Rerank."""
    headers = {
        "Authorization": f"Bearer {NVIDIA_API_KEY}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    payload = {
        "model": RERANK_MODEL,
        "query": {"text": question},
        "passages": [{"text": c["text"]} for c in candidates],
    }

    response = requests.post(RERANK_URL, headers=headers, json=payload)
    response.raise_for_status()
    result = response.json()

    rankings = result.get("rankings", [])

    reranked = []
    for rank_item in rankings:
        idx = rank_item["index"]
        reranked.append({
            **candidates[idx],
            "relevance_score": rank_item.get("logit"),
        })
    return reranked


def retrieve(question: str, n_candidates: int = 20, top_k: int = 5) -> list[dict]:
    """Question -> embed -> vector search (wide) -> rerank -> narrowed top chunks."""
    question_vector = embedder.embed_query(question)

    results = collection.query(
        query_embeddings=[question_vector],
        n_results=n_candidates,
    )

    candidate_texts = results["documents"][0]
    candidate_metadatas = results["metadatas"][0]

    if not candidate_texts:
        return []

    candidates = [
        {"text": text, "metadata": meta}
        for text, meta in zip(candidate_texts, candidate_metadatas)
    ]

    reranked = rerank(question, candidates)
    return reranked[:top_k]