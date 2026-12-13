from ingestion.parse import parse_pdf
from ingestion.chunk import chunk_document
from ingestion.embed_store import embed_and_store, collection

def ingest_document(pdf_path: str, source_doc: str, doc_type: str = 'notes'):
    print(f"Ingestig {source_doc}...")
    results = parse_pdf(pdf_path)
    chunks = chunk_document(results, source_doc=source_doc, doc_type=doc_type)
    embed_and_store(chunks)
    print(f"Done. Collection now has {collection.count()} chunks total.")


if __name__ == "__main__":
    ingest_document(
        pdf_path="data/pass0.pdf",
        source_doc="attention_is_all_you_need.pdf",
        doc_type="paper",
    )