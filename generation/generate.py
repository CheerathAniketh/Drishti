from generation.llm_client import get_llm

llm = get_llm()


SYSTEM_PROMPT = """You are Drishti, a document question-answering assistant.
Answer the user's question using ONLY the provided context chunks below.
If the context does not contain enough information to answer, say so clearly — do not guess or use outside knowledge.
Each chunk is labeled with its document and page. When you use a chunk, cite it like (COA_1.pdf, page 4).
Never mix up documents: pages with the same number in different documents are different content.
Be concise and precise."""


def _label(meta: dict) -> str:
    doc = meta.get("source_doc", "?")
    page = meta.get("page_number", "?")
    return f"{doc}, page {page}"


def build_context(chunks: list[dict]) -> str:
    """Format retrieved chunks into a context block labeled with document and page."""
    parts = [f"[{_label(c['metadata'])}]\n{c['text']}" for c in chunks]
    return "\n\n---\n\n".join(parts)


def generate_answer(question: str, chunks: list[dict]) -> dict:
    """Generate a final answer from retrieved chunks + the question."""
    if not chunks:
        return {
            "answer": "I couldn't find anything relevant in the document to answer that.",
            "sources": [],
            "citations": [],
        }

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Context:\n\n{build_context(chunks)}\n\nQuestion: {question}"},
    ]
    response = llm.invoke(messages)

    # unique (doc, page) pairs, in retrieval-rank order
    citations, seen = [], set()
    for c in chunks:
        m = c["metadata"]
        key = (m.get("source_doc"), m.get("page_number"))
        if key not in seen:
            seen.add(key)
            citations.append({"doc": key[0], "page": key[1]})

    return {
        "answer": response.content,
        "sources": sorted({c["page"] for c in citations}),  # kept so the current frontend still works
        "citations": citations,
    }