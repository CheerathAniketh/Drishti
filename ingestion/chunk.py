from langchain_text_splitters import RecursiveCharacterTextSplitter

# Tuned for dense academic/technical text — adjust later once eval set shows how retrieval performs
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150


def chunk_page(markdown_text: str, page_number: int, source_doc: str, doc_type: str = "notes") -> list[dict]:
    """Split one page's cleaned markdown into chunks with metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],  # try paragraph breaks first, fall back gradually
    )

    raw_chunks = splitter.split_text(markdown_text)

    chunks = []
    for i, chunk_text in enumerate(raw_chunks):
        chunks.append({
            "text": chunk_text,
            "metadata": {
                "source_doc": source_doc,
                "page_number": page_number,
                "chunk_index": i,
                "doc_type": doc_type,
            },
        })
    return chunks


def chunk_document(parsed_pages: list[dict], source_doc: str, doc_type: str = "notes") -> list[dict]:
    """Chunk every page of a parsed document, skip pages flagged as suspect."""
    all_chunks = []
    for page in parsed_pages:
        if page["is_suspect"]:
            print(f"Skipping page {page['page_number']} — flagged as suspect, not chunking")
            continue
        page_chunks = chunk_page(
            markdown_text=page["markdown"],
            page_number=page["page_number"],
            source_doc=source_doc,
            doc_type=doc_type,
        )
        all_chunks.extend(page_chunks)
    return all_chunks