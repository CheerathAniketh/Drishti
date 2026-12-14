import sys

from ingestion.parse import parse_pdf
from ingestion.chunk import chunk_document
from ingestion.embed_store import embed_and_store, collection


def ingest_document(pdf_path: str, source_doc: str, doc_type: str = "notes"):
    print(f"Ingesting {source_doc}...")
    results = parse_pdf(pdf_path)
    chunks = chunk_document(results, source_doc=source_doc, doc_type=doc_type)
    embed_and_store(chunks)
    print(f"Done. Collection now has {collection.count()} chunks total.")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python ingest.py <pdf_path> <source_doc_name> <doc_type>")
        print("Example: python ingest.py data/DBMS.pdf dbms_lab_notes.pdf lab_notes")
        sys.exit(1)

    ingest_document(
        pdf_path=sys.argv[1],
        source_doc=sys.argv[2],
        doc_type=sys.argv[3],
    )