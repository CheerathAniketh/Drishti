# Drishti Document AI

**Drishti** (Sanskrit for *vision*) answers questions over PDFs, including handwritten notes. It parses each page from its image, retrieves and reranks the relevant chunks, and answers with the document name and page for every source.

![Drishti landing page](docs/LandingPage.png)

## Highlights

- **11 documents, 530 pages, 2,163 chunks** in one index: the original Transformer paper (11 pages), handwritten DBMS lab notes (47 pages), the 345-page WEF Future of Jobs Report 2027 (1,880 chunks), and 8 handwritten or slide-based course assignments (127 pages across COA, DBMS, Discrete Mathematics, IE and OS).
- **Typically 1 to 3s per answer** in manual testing (retrieval 0.9 to 2.8s, generation 0.5 to 1.8s).
- **Generation latency cut from 4 to 160s+ to about 1s** by moving from NVIDIA's free-tier 550B model to Groq's 120B model. Swapping providers took one config change.
- **Every answer cites document and page**, and a question can be scoped to one document from the sidebar.
- **Two-pass retrieval** so a 1,880-chunk report cannot crowd out small handwritten documents (see Results).
- **Resumable ingestion**: per-page parse cache (3 retries per page), batched embedding (100 chunks per batch, 5 retries). A 502 mid-run lost nothing, and a 500 from the parse API on a handwritten page was retried successfully.
- **28 low-content chunks filtered** before embedding (26 from the WEF report, 2 from the assignments).
- **2 production-style bugs found and fixed**: a reranker content-filter rejection that failed whole batches, and one large document crowding out the rest of the index (both under Results).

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

Everything below is checked by hand against the source pages. It is not a benchmark.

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

**A bug found by testing: reranker content filter.** One WEF question failed with a 422. NVIDIA's content filter rejected a single benign chunk (an appendix page), and with it the whole batch of 20. Reranking now falls back to scoring passages one at a time and drops any the API refuses. The cost is that retrieval took about 10s on that query instead of 1 to 2s, and only when the filter fires.

**A finding from testing: one big document dominates open search.** The WEF report holds 1,880 of 2,163 chunks. Asking the half-adder question across all documents returned five WEF chunks and no answer, because the handwritten slide never reached the top 20. Scoping to the right document answered correctly. The two-pass search above fixed this question. It is one question, so treat it as a fix for a known failure, not proof that cross-document ranking is solved.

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

- Handwriting OCR makes letter-level mistakes. Examples seen: "address" read as "addus", `&` read as "l", `>` read as "7", and `F` read as `T` on a logic page. Logical symbols are the most fragile.
- Diagrams and charts are extracted as flat text labels, not as structure. Chart and table pages in the WEF report have not been checked systematically.
- Cross-document ranking has been tested on a handful of questions, not systematically. Scoping to one document is the reliable path.
- The two-pass search excludes one large document by its hardcoded file name (`BIG_DOC` in `retrieval/retrieve.py`).
- Reranking always keeps 5 chunks, so some cited pages may be only loosely relevant.
- The reranker's content filter can reject benign chunks. They are dropped, so a relevant page can be missing from an answer, and the fallback is slower.
- No formal evaluation yet, only the manual tests above.
- Each question is answered on its own: the chat UI has no conversation memory, and the API takes only the question and an optional document.
- Friendly document names in the sidebar come from a map in `frontend/app.js`. A new PDF still appears, with a name cleaned up from its file name.
- The UI loads marked, DOMPurify and KaTeX from a CDN, so it needs an internet connection.
- PDF only.

## Roadmap

- [ ] Golden-set evaluation (`eval/`), with a rerank on/off comparison and a systematic cross-document test
- [ ] Conversation memory (pass chat history to the API)
- [ ] Relevance-score cutoff instead of a fixed top 5
- [ ] Exclude large documents from the first search pass by chunk count, instead of a hardcoded name
- [ ] Route a question to the likely document automatically
- [ ] Exclude known filter-rejected chunks up front, instead of the slow fallback
- [ ] PPTX ingestion
