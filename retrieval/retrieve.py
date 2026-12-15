from concurrent.futures import ThreadPoolExecutor

import requests
from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings

from config import NVIDIA_API_KEY, EMBED_MODEL, RERANK_MODEL
from ingestion.embed_store import collection

embedder = NVIDIAEmbeddings(model=EMBED_MODEL, api_key=NVIDIA_API_KEY)

RERANK_URL = "https://ai.api.nvidia.com/v1/retrieval/nvidia/nemotron-3.5-rerank-8b/reranking"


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
            m = c["metadata"]
            print(f"  ⚠ dropped {m.get('source_doc')} page {m.get('page_number')} (rejected by API)")
            return None
        rankings = r.json().get("rankings", [])
        return {**c, "relevance_score": rankings[0].get("logit")} if rankings else None

    with ThreadPoolExecutor(max_workers=10) as pool:
        scored = [s for s in pool.map(score_one, candidates) if s]

    return sorted(scored, key=lambda x: x["relevance_score"], reverse=True)


BIG_DOC = "wef_future_of_jobs_2027.pdf"  # the 345-page report that dominates open searches


def _search(vector, n: int, where: dict | None = None) -> list[dict]:
    args = {"query_embeddings": [vector], "n_results": n}
    if where:
        args["where"] = where
    res = collection.query(**args)
    return [
        {"text": t, "metadata": m}
        for t, m in zip(res["documents"][0], res["metadatas"][0])
    ]


def retrieve(question: str, n_candidates: int = 20, top_k: int = 5,
             doc: str | None = None) -> list[dict]:
    """Question -> embed -> vector search -> rerank -> top chunks.
    One document: search only it. All documents: two passes (top overall plus
    top from everything except the big report) so a 1,880-chunk report cannot
    crowd out small handwritten documents."""
    vector = embedder.embed_query(question)

    if doc:
        in_doc = len(collection.get(where={"source_doc": doc})["ids"])
        if in_doc == 0:
            return []
        candidates = _search(vector, min(n_candidates, in_doc), {"source_doc": doc})
    else:
        half = n_candidates // 2
        merged = _search(vector, half) + _search(vector, half, {"source_doc": {"$ne": BIG_DOC}})
        seen, candidates = set(), []
        for c in merged:
            if c["text"] not in seen:
                seen.add(c["text"])
                candidates.append(c)

    if not candidates:
        return []

    return rerank(question, candidates)[:top_k]
