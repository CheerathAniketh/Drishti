import os
import time

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from generation.generate import generate_answer
from retrieval.retrieve import retrieve, collection

app = FastAPI(title="Drishti")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = "frontend"
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


class QueryRequest(BaseModel):
    question: str
    doc: str | None = None  # optional: restrict the search to one document

@app.middleware("http")
async def no_cache(request, call_next):
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.startswith("/static"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def serve_frontend():
    return FileResponse(os.path.join(FRONTEND_DIR, "index.html"))


@app.get("/documents")
def documents():
    """List loaded documents with chunk counts, read from Chroma."""
    metas = collection.get(include=["metadatas"])["metadatas"]
    docs: dict[str, dict] = {}
    for m in metas:
        d = docs.setdefault(
            m["source_doc"],
            {"name": m["source_doc"], "type": m.get("doc_type"), "chunks": 0},
        )
        d["chunks"] += 1
    return sorted(docs.values(), key=lambda d: d["name"])


@app.post("/query")
def query(req: QueryRequest):
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question is empty.")

    # retrieval, with one retry
    t0 = time.perf_counter()
    chunks = None
    for attempt in (1, 2):
        try:
            chunks = retrieve(question, doc=req.doc)
            break
        except Exception as e:
            print(f"  ⚠ retrieve failed (attempt {attempt}): {e}")
            if attempt == 2:
                raise HTTPException(
                    status_code=502,
                    detail=f"Retrieval failed after retry: {e}",
                )
    retrieval_s = time.perf_counter() - t0

    # generation
    t1 = time.perf_counter()
    try:
        result = generate_answer(question, chunks)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Generation failed: {e}")
    generation_s = time.perf_counter() - t1

    return {
        "answer": result["answer"],
        "sources": result["sources"],
        "citations": result["citations"],
        "retrieval_time": round(retrieval_s, 2),
        "generation_time": round(generation_s, 2),
    }