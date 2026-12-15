import requests
from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings
from concurrent.futures import ThreadPoolExecutor
from config import NVIDIA_API_KEY, EMBED_MODEL, RERANK_MODEL
from ingestion.embed_store import collection

embedder = NVIDIAEmbeddings(model=EMBED_MODEL, api_key=NVIDIA_API_KEY)

RERANK_URL = "https://ai.api.nvidia.com/v1/retrieval/nvidia/nemotron-3.5-rerank-8b/reranking"

RERANK_MODEL_NAME = "nvidia/nemotron-3.5-rerank-8b"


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



def _rerank_call(question: str, texts: list[str]):
    headers = {
        "Authorization": f"Bearer {NVIDIA_API_KEY}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    payload = {
        "model": RERANK_MODEL,
        "query": {"text": question},
        "passages": [{"text": t} for t in texts],
    }
    return requests.post(RERANK_URL, headers=headers, json=payload, timeout=60)


def rerank(question: str, candidates: list[dict]) -> list[dict]:
    """Rerank candidates. If the API's content filter rejects the batch,
    score passages one at a time and drop the ones it refuses."""
    texts = [c["text"] for c in candidates]
    response = _rerank_call(question, texts)

    if response.status_code == 200:
        rankings = response.json().get("rankings", [])
        return [{**candidates[r["index"]], "relevance_score": r.get("logit")}
                for r in rankings]

    if response.status_code != 422:
        response.raise_for_status()

    # batch rejected: score each passage alone, skip the rejected ones
    print("  ⚠ rerank batch rejected (422), scoring passages individually")

    def score_one(c):
        r = _rerank_call(question, [c["text"]])
        if r.status_code != 200:
            print(f"  ⚠ dropped page {c['metadata'].get('page_number')} (rejected by API)")
            return None
        rankings = r.json().get("rankings", [])
        return {**c, "relevance_score": rankings[0].get("logit")} if rankings else None

    with ThreadPoolExecutor(max_workers=10) as pool:
        scored = [s for s in pool.map(score_one, candidates) if s]

    return sorted(scored, key=lambda x: x["relevance_score"], reverse=True)