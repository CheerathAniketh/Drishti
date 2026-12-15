# Drishti Document AI

**Drishti** is a document question-answering system for scanned and handwritten PDFs. It covers the full pipeline: page-level OCR, chunking, embedding, two-stage retrieval with reranking, and grounded generation that cites the document and page for every answer.

![Drishti landing page](docs/LandingPage.png)

## Highlights

- **Document AI pipeline over 11 documents, 530 pages, 2,163 chunks**, including 127 handwritten or slide-based assignment pages, a 345-page report (1,880 chunks) and a research paper.
- **OCR on handwriting.** Each page is rendered to an image and parsed by a vision-language parse model, with a per-page cache, 3 retries per page, a check for suspiciously short output, and a filter that dropped 28 low-content chunks before embedding.
- **Two-stage retrieval.** Vector search over 20 candidates, then a dedicated reranker keeps the top 5. Cross-document search runs two passes so one large document cannot crowd out the rest.
- **Grounded answers.** Chunks are labeled with document and page in the prompt, citations are returned as (document, page) pairs, and the model declines when the retrieved context does not contain the answer.
- **Model comparison on latency.** Moving generation from NVIDIA's free-tier 550B model to Groq's 120B model cut generation time from 4 to 160s+ to about 1s. Provider choice is isolated to one config file and one module.
- **Failure handling.** Resumable ingestion (batched embedding with 5 retries per batch) survived a mid-run 502 with no lost work. Two retrieval failures were diagnosed from raw responses and fixed (see Failure analysis).

## Example: Drishti vs a general-purpose chatbot

Same question: *How many half adders does an n-bit binary incrementer need?*

ChatGPT answers n − 1. Drishti answers n and cites the course slide (`COA_2.pdf`, p. 5).

**ChatGPT**

<img src="docs/ChatGPT.png" width="650" alt="ChatGPT answer">

**Drishti**

<img src="docs/Drishti.png" width="650" alt="Drishti answer">

The handwritten source page states: "An n-bit binary incrementer requires n half adders."

<img src="docs/Notes.png" width="450" alt="Handwritten source page, COA_2.pdf page 5">

n − 1 is a valid count for some circuit designs (the least significant bit can use a NOT gate). This is not a claim that ChatGPT is wrong in general. It shows that Drishti answers from the loaded course material and shows where the answer came from.

## How it works

```
Ingest:  PDF -> page images -> parse (nemotron-3.5-parse) -> clean -> chunk
         -> embed (nemotron-3.5-embed-8b) -> Chroma

Query:   question -> embed -> vector search (20 candidates, Chroma)
         -> rerank (nemotron-3.5-rerank-8b, top 5)
         -> generate (Groq gpt-oss-120b) -> answer + document/page citations
```

Parsing, embedding and reranking run on [NVIDIA NIM](https://build.nvidia.com) endpoints, generation on Groq, and the vector store (Chroma) runs locally with on-disk persistence.

**Retrieval modes.** Scoped to one document, the search runs only inside it. Across all documents, it runs two passes (top 10 overall, plus top 10 from everything except the large WEF report), merges them, and reranks.

**Frontend.** FastAPI serves a ChatGPT-style chat UI in plain HTML, CSS and JavaScript (no build step). The sidebar is filled from `/documents`, so a newly ingested PDF appears after a refresh. Clicking a document scopes questions to it. Answers show document and page chips, timings, typeset formulas (KaTeX) and a retry button on errors.

## Project structure

```
Drishti/
├── config.py            # model names, endpoints, provider, DB path
├── ingest.py            # entrypoint: ingest a PDF (optional max_pages)
├── main.py              # FastAPI app: /query, /documents and the frontend
├── logger.py            # per-query log (question, timings, sources) -> logs/
├── requirements.txt
├── ingestion/
│   ├── parse.py         # page images -> parse model -> markdown, cached per page
│   ├── chunk.py         # markdown -> metadata-tagged chunks
│   └── embed_store.py   # batched embed + upsert into Chroma, with retries
├── retrieval/
│   └── retrieve.py      # one- or two-pass vector search -> rerank (content-filter fallback)
├── generation/
│   ├── generate.py      # chunks + question -> answer with document/page citations
│   └── llm_client.py    # the one place the LLM provider is chosen
├── frontend/
│   ├── index.html       # page layout
│   ├── style.css        # dark chat theme
│   └── app.js           # chat logic, document scoping, markdown + formula rendering
├── eval/                # golden-set scaffold (not yet populated)
├── docs/                # screenshots used in this README
├── data/                # source PDFs and per-page parse cache (gitignored)
└── drishti_db/          # Chroma persistence (gitignored)
```

## Results

Verified manually against the source pages. Sample sizes are small and listed exactly.

| Test | Result |
|---|---|
| 9 questions on the paper and DBMS notes, including out-of-scope and cross-document traps | 9/9 correct by eye |
| 6 questions after adding the WEF report (figures, a broad question, a refusal, a cross-document trap, a paper regression) | 6/6 correct by eye, after one bug fix (below) |
| Handwritten COA question, searched across all documents: *half adders in an n-bit incrementer* | Correct ("n"), cites `COA_2.pdf` p. 5, matches the handwritten page |
| Retrieval time | About 0.9 to 2.8s |
| Generation time on Groq (120B) | About 0.5 to 1.8s |
| Generation time on NVIDIA free tier (550B), used earlier | About 4s to over 160s |
| Ingest of the 345-page report | About 55 minutes of parsing (5 to 6s per page), under a minute to embed |

The two generation timings use different models.

## Failure analysis

**1. Reranker rejected whole batches (HTTP 422).**
*Symptom:* a WEF question returned a 502 after retries. *Diagnosis:* the logs only showed the status line, so the request was replayed outside the server and the response body read: "input rejected by content safety screening". Testing passages one at a time isolated a single benign appendix page as the trigger, and the batch failed as a unit. *Fix:* on a 422, the reranker scores passages individually in parallel and drops the ones the API refuses. *Cost:* about 10s retrieval on affected queries instead of 1 to 2s. *Remaining gap:* the dropped page cannot contribute to the answer.

**2. One large document crowded out the index.**
*Symptom:* a question about a handwritten COA slide, searched across all documents, returned five chunks from the 345-page report and no answer. *Diagnosis:* the report holds 1,880 of 2,163 chunks, and OCR noise in handwritten text moves it further from clean query embeddings. Scoping to the right document answered correctly, which ruled out the OCR and the generation step. *Fix:* two-pass candidate search (top 10 overall plus top 10 excluding the large document), merged before reranking. *Remaining gap:* verified on one question, and the large document is excluded by file name.

**3. Handwriting OCR errors on logic notation (observed, not fixed).**
On a discrete mathematics page the parser read `&` as `l`, `>` as `7` and `F` as `T`, which can invert a truth-value statement. Ordinary prose degrades gracefully ("address" read as "addus" still retrieves), but symbols do not. Mitigation options are a second parse pass for symbol-heavy pages and a correctness check against the page image.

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

Ingest a document. Use a unique file name for each one, because the parse cache and chunk IDs are keyed on it:

```bash
python ingest.py <pdf_path> <source_doc_name> <doc_type> [max_pages]
```

Stop the server while ingesting so only one process writes to Chroma. Then start the app and open http://127.0.0.1:8000:

```bash
uvicorn main:app --reload
```

## Design decisions

- **Two-stage retrieval.** A wide vector search is narrowed by a dedicated reranker (top 5), instead of trusting raw vector similarity. The LLM is called once per query.
- **Two-pass search across documents.** A large document is searched separately from the rest so it cannot fill every candidate slot.
- **Document-aware citations.** Each chunk is labeled with its document and page in the prompt, and the API returns `(document, page)` pairs, so pages with the same number in different documents are never confused.
- **Provider isolation.** `generation/llm_client.py` builds the LLM, so changing provider or model touches `config.py` and that one file.
- **Switched generation to Groq on measured latency.** See Results.
- **Metadata on every chunk** (source document, page, chunk index, type).
- **Built for failure.** Parsed pages are cached, embedding is batched with upserts, and API calls retry. Ingestion can be rerun and resumes where it stopped.
- **OCR sanity checks.** Suspiciously short page output is flagged, and low-content chunks are dropped before embedding.
- **Chroma, local and persistent.** No external infrastructure for a single-user project, with cosine distance to match the embedding model.

## Known limitations

- **Handwriting OCR is imperfect**, and logical and mathematical symbols are the most fragile.
- **Diagrams and charts are extracted as flat text**, not as structure.
- **No relevance cutoff.** Reranking always keeps the top 5 chunks, so some citations can be loosely relevant.
- **Retrieval quality is validated manually**, on a small set of questions checked against source pages. There is no labeled eval set yet.
- **Stateless queries.** No conversation memory.

## Roadmap

- Labeled evaluation set with retrieval metrics (hit rate, MRR) and rerank on/off comparison (`eval/`)
- Hybrid search (BM25 plus vector) alongside the dense search
- Relevance-score cutoff in place of a fixed top 5
- Document routing, and chunk-count-based handling of large documents in place of the hardcoded exclusion
- Second-pass parsing for symbol-heavy handwritten pages
- Conversation memory
