from langchain_nvidia_ai_endpoints import ChatNVIDIA

from config import NVIDIA_API_KEY, GENERATION_MODEL

llm = ChatNVIDIA(
    model=GENERATION_MODEL,
    api_key=NVIDIA_API_KEY,
    temperature=0.2,  # low — we want grounded answers, not creative ones
    top_p=0.9,
    max_tokens=1024,
)

SYSTEM_PROMPT = """You are Drishti, a document question-answering assistant.
Answer the user's question using ONLY the provided context chunks below.
If the context does not contain enough information to answer, say so clearly — do not guess or use outside knowledge.
When you use information from a chunk, cite its page number in parentheses, e.g. (page 4).
Be concise and precise."""


def build_context(chunks: list[dict]) -> str:
    """Format retrieved chunks into a context block with page references."""
    parts = []
    for c in chunks:
        page = c["metadata"].get("page_number", "?")
        parts.append(f"[page {page}]\n{c['text']}")
    return "\n\n---\n\n".join(parts)


def generate_answer(question: str, chunks: list[dict]) -> dict:
    """Generate a final answer from retrieved chunks + the question."""
    if not chunks:
        return {
            "answer": "I couldn't find anything relevant in the document to answer that.",
            "sources": [],
        }

    context = build_context(chunks)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Context:\n\n{context}\n\nQuestion: {question}"},
    ]

    response = llm.invoke(messages)

    sources = sorted(set(c["metadata"].get("page_number") for c in chunks))

    return {
        "answer": response.content,
        "sources": sources,
    }