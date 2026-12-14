import time
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse


from retrieval.retrieve import retrieve
from generation.generate import generate_answer
from logger import log_query

app = FastAPI(title="Drishti", description="Document AI — OCR + RAG pipeline")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="frontend"), name="static")


@app.get("/")
def serve_frontend():
    return FileResponse("frontend/index.html")

    
class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    answer: str
    sources: list[int]
    retrieval_time: float
    generation_time: float


def call_with_retry(func, *args, max_retries=1, delay=2, **kwargs):
    """Call func, retry once on failure, raise the last exception if still failing."""
    last_exception = None
    for attempt in range(max_retries + 1):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            last_exception = e
            print(f"  ⚠ {func.__name__} failed (attempt {attempt + 1}): {e}")
            if attempt < max_retries:
                time.sleep(delay)
    raise last_exception


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")

    try:
        retrieval_start = time.time()
        chunks = call_with_retry(retrieve, request.question)
        retrieval_time = time.time() - retrieval_start
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Retrieval failed after retry: {e}")

    try:
        generation_start = time.time()
        result = call_with_retry(generate_answer, request.question, chunks)
        generation_time = time.time() - generation_start
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Generation failed after retry: {e}")

    log_query(request.question, retrieval_time, generation_time, result["sources"])

    return QueryResponse(
        answer=result["answer"],
        sources=result["sources"],
        retrieval_time=round(retrieval_time, 2),
        generation_time=round(generation_time, 2),
    )