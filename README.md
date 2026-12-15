# Drishti Document AI

**Drishti** (Sanskrit for *vision*) answers questions over PDFs, including handwritten notes. It parses each page from its image, retrieves and reranks the relevant chunks, and answers with page citations.

## Highlights

- **3 documents, 1,980 chunks** in one index: the original Transformer paper ("Attention Is All You Need"), handwritten DBMS notes, and the 345-page WEF Future of Jobs Report 2027 (1,880 chunks).
- **About 2 to 4s end to end**: retrieval 1.1 to 2.7s, generation 0.5 to 1.8s.
- **Generation latency cut from 4 to 160s+ to about 1s** by moving from NVIDIA's free-tier 550B model to Groq's 120B model. Swapping providers took one config change.
- **15 of 15 hand-checked questions answered correctly** across the three documents, including out-of-scope refusals and cross-document traps (one bug found by testing and fixed, see Results).
- **Resumable ingestion**: per-page parse cache (3 retries per page), batched embedding (100 chunks per batch, 5 retries). A 502 mid-run lost nothing.
- **26 junk chunks filtered** from the 345-page report before embedding.

## How it works

```
Ingest:  PDF -> page images -> parse (nemotron-3.5-parse) -> clean -> chunk
         -> embed (nemotron-3.5-embed-8b) -> Chroma

Query:   question -> embed -> vector search (top 20, Chroma)
         -> rerank (nemotron-3.5-rerank-8b, top 5)
         -> generate (Groq gpt-oss-120b) -> answer + page citations
```

Parsing, embedding and reranking run on [NVIDIA NIM](https://build.nvidia.com) endpoints, generation on Groq, and the vector store (Chroma) runs locally with on-disk persistence. FastAPI serves a ChatGPT-style chat UI built with plain HTML, CSS and JavaScript (no build step). It shows page-citation chips, per-answer timings, typeset formulas (KaTeX) and a retry button on errors.

## Project structure

```
Drishti/
├── config.py            # model names, endpoints, provider, DB path
├── ingest.py            # entrypoint: ingest a PDF (optional max_pages)
├── main.py              # FastAPI app: /query and the frontend
├── logger.py            # per-query log (question, timings, sources) -> logs/
├── test.py              # ask questions from the terminal, no UI
├── requirements.txt
├── ingestion/
│   ├── parse.py         # page images -> parse model -> markdown, cached per page
│   ├── chunk.py         # markdown -> metadata-tagged chunks
│   └── embed_store.py   # batched embed + upsert into Chroma, with retries
├── retrieval/
│   └── retrieve.py      # vector search -> rerank (with content-filter fallback)
├── generation/
│   ├── generate.py      # chunks + question -> answer with citations
│   └── llm_client.py    # the one place the LLM provider is chosen
├── frontend/
│   ├── index.html       # page layout
│   ├── style.css        # dark chat theme
│   └── app.js           # chat logic, markdown + formula rendering
├── eval/                # golden-set scaffold (not yet populated)
├── data/                # source PDFs and per-page parse cache (gitignored)
└── drishti_db/          # Chroma persistence (gitignored)
```

## Results

Hand-checked on three documents: the "Attention Is All You Need" paper, handwritten DBMS notes, and the WEF Future of Jobs Report 2027.

| Test | Result |
|---|---|
| 9 questions on the paper and DBMS notes, including out-of-scope and cross-document traps | 9/9 correct by eye |
| 6 questions after adding the WEF report (figures, a broad question, a refusal, a cross-document trap, a paper regression) | 6/6 correct by eye, after one bug fix (below) |
| Retrieval time | About 1.1 to 2.7s |
| Generation time on Groq (120B) | About 0.5 to 1.8s |
| Generation time on NVIDIA free tier (550B), used earlier | About 4s to over 160s |
| Ingest of the 345-page report | About 55 minutes of parsing (5 to 6s per page), under a minute to embed |

This is a small manual test, not a benchmark, and the two generation timings use different models.

**A bug found by testing.** One WEF question failed with a 422 from the reranker. NVIDIA's content filter had rejected a single benign chunk (an appendix page), and with it the whole batch of 20. Reranking now falls back to scoring passages one at a time and drops any the API refuses. The cost is that retrieval took about 10s on that query instead of 1 to 2s, and only when the filter fires.

## Setup

Requires Python 3.12.

```bash
git clone https://github.com/CheerathAniketh/Drishti.git
cd Drishti
python3.12 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` with `NVIDIA_API_KEY` (from [build.nvidia.com](https://build.nvidia.com)) and `GROQ_API_KEY`.

## Usage

Ingest a document. The first 10 pages make a good test run:

```bash
python ingest.py <pdf_path> <source_doc_name> <doc_type> [max_pages]
```

Start the app and open http://127.0.0.1:8000:

```bash
uvicorn main:app --reload
```

## Design decisions

- **Two-stage retrieval.** A wide vector search (top 20) is narrowed by a dedicated reranker (top 5), instead of trusting raw vector similarity. The cheap stages handle volume and the LLM is called once per query.
- **Provider isolation.** `generation/llm_client.py` builds the LLM, so changing provider or model touches `config.py` and that one file.
- **Switched generation to Groq on measured latency.** See Results.
- **Metadata on every chunk** (source document, page, chunk index, type), so every answer cites its pages.
- **Built for failure.** Parsed pages are cached, embedding is batched with upserts, and API calls retry. Ingestion can be rerun and resumes where it stopped.
- **OCR sanity checks.** Suspiciously short page output is flagged, and low-content chunks are dropped before embedding.
- **Chroma, local and persistent.** No external infrastructure for a single-user project, with cosine distance to match the embedding model.

## Known limitations

- Handwriting OCR can confuse similar characters, such as 0 and O.
- Diagrams and charts are extracted as flat text labels, not as structure. Chart and table pages in the WEF report have not been checked systematically.
- All documents share one collection, with no per-document filter.
- Reranking always keeps 5 chunks, so some cited pages may be only loosely relevant.
- The reranker's content filter can reject benign chunks. They are dropped, so a relevant page can be missing from an answer, and the fallback is slower.
- No formal evaluation yet, only the manual tests above.
- Each question is answered on its own: the chat UI has no conversation memory, and the API takes only the question.
- Source chips show page numbers but not which document they come from.
- The UI loads marked, DOMPurify and KaTeX from a CDN, so it needs an internet connection.
- PDF only.

## Roadmap

- [ ] Golden-set evaluation with a rerank on/off comparison
- [ ] Per-document filter on `source_doc`, and document names on the source chips
- [ ] Conversation memory (pass chat history to the API)
- [ ] Relevance-score cutoff instead of a fixed top 5
- [ ] Exclude known filter-rejected chunks up front, instead of the slow fallback
- [ ] PPTX ingestion