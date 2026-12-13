# Drishti

**Drishti** (Sanskrit for *vision/sight*) is a document AI pipeline combining OCR-based parsing, chunking, embeddings, and retrieval — built to apply real evaluation discipline to a RAG system from day one, rather than bolting evaluation on after the fact.

## Status

🚧 **Work in progress.** Ingestion and retrieval are working end-to-end. Generation and the evaluation harness are not yet built.

## Pipeline

```
PDF → [parse: image → markdown]   (nvidia/nemotron-3.5-parse)
    → [chunk: markdown → chunks with metadata]
    → [embed: chunk → vector]      (nvidia/nemotron-3.5-embed-8b)
    → [store: vector → Chroma]

Query → [embed question]           (nvidia/nemotron-3.5-embed-8b)
      → [vector search: top ~20]   (Chroma)
      → [rerank: top ~20 → top 5]  (nvidia/nemotron-3.5-rerank-8b)
      → [generate: answer]         (nvidia/nemotron-3-ultra-550b-a55b)  — not yet built
```

All reasoning/embedding/parsing models run remotely via [NVIDIA NIM](https://build.nvidia.com) endpoints. The vector store (Chroma) runs locally with on-disk persistence.

## Project structure

```
Drishti/
├── config.py           # model names, endpoints, DB path — single source of truth
├── ingest.py           # entrypoint: run the full ingestion pipeline on a document
│
├── ingestion/
│   ├── parse.py         # PDF → page images → nemotron-3.5-parse → cleaned markdown
│   ├── chunk.py         # markdown → metadata-tagged chunks
│   └── embed_store.py   # chunks → embeddings → Chroma
│
├── retrieval/
│   └── retrieve.py       # question → embed → vector search → rerank → top chunks
│
├── generation/
│   └── generate.py       # (not yet implemented) chunks + question → final answer
│
├── eval/
│   ├── golden_set.json   # (not yet populated) hand-verified Q&A pairs
│   └── run_eval.py       # (not yet implemented) runs pipeline against golden_set
│
├── data/                 # source PDFs (gitignored)
└── drishti_db/           # Chroma persistence (gitignored, auto-created)
```

## Setup

```bash
python3.12 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in your real API keys
```

Requires an `NVIDIA_API_KEY` from [build.nvidia.com](https://build.nvidia.com).

## Usage

Ingest a document:
```bash
python ingest.py
```

Query the retrieval pipeline interactively:
```bash
python test.py
```

## Design decisions

- **Chroma, local + persistent** — simple, no external infra needed for a single-user project; `hnsw:space: cosine` matches the embedding model's similarity metric.
- **Two-stage retrieval** — wide vector search (top ~20) narrowed by a dedicated reranker (top 5), rather than trusting raw vector similarity alone. Cheap/fast models (embed, rerank) handle the high-volume stages; the expensive reasoning model is only called once per query, for generation.
- **Metadata on every chunk** — source document, page number, chunk index, doc type — so retrieved chunks can be traced back to their origin (citations) rather than returning bare text.
- **OCR sanity checks on ingestion** — pages that parse to suspiciously short output are flagged rather than silently embedded as noise.
- **Eval-first** — a golden Q&A set (see `eval/`) is used to measure pipeline changes (e.g. rerank on/off) rather than relying on spot-checking.

## Known limitations

- Diagram/figure content is extracted as flat text labels, not structural descriptions — Drishti understands text *within* a diagram, not the diagram's visual structure.
- Dense mathematical notation (e.g. exponents in formulas) can be mangled slightly during OCR parsing; verified against source before trusting generated explanations of formulas.
- PDF only for now — PPTX support (native slides) is a planned addition.

## Roadmap

- [ ] `generation/generate.py` — final answer generation with citations
- [ ] `eval/` — golden set + eval runner, baseline accuracy measurement
- [ ] Rerank on/off A-B comparison against the eval set
- [ ] PPTX ingestion support
- [ ] Failure handling / retries for NIM API calls
- [ ] Structured logging across pipeline stages