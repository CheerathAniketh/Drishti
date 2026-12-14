import re
import sys

from ingestion.parse import parse_pdf
from ingestion.chunk import chunk_document
from ingestion.embed_store import embed_and_store, collection


def ingest_document(pdf_path: str, source_doc: str, doc_type: str = "notes",
                    max_pages: int | None = None):
    print(f"Ingesting {source_doc}...")
    results = parse_pdf(pdf_path, max_pages=max_pages)
    chunks = chunk_document(results, source_doc=source_doc, doc_type=doc_type)

    before = len(chunks)
    chunks = [c for c in chunks
              if len(re.sub(r"[\W\d_]", "", c["text"])) >= 20]  # needs 20+ letters
    print(f"Dropped {before - len(chunks)} junk chunks")

    embed_and_store(chunks)
    print(f"Done. Collection now has {collection.count()} chunks total.")


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5):
        print("Usage: python ingest.py <pdf_path> <source_doc_name> <doc_type> [max_pages]")
        sys.exit(1)

    max_pages = int(sys.argv[4]) if len(sys.argv) == 5 else None
    ingest_document(sys.argv[1], sys.argv[2], sys.argv[3], max_pages)