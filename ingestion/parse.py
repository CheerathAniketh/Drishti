import os
import time
import json
import requests
import pymupdf  
import re
from config import NVIDIA_API_KEY, PARSE_MODEL_URL


CACHE_ROOT = "data/parsed_cache"


def parse_pdf(pdf_path: str, max_pages: int | None = None) -> list[dict]:
    """PDF -> per-page parsed results. Raw output is cached per page, so reruns are free."""
    doc_name = os.path.splitext(os.path.basename(pdf_path))[0]
    cache_dir = os.path.join(CACHE_ROOT, doc_name)
    os.makedirs(cache_dir, exist_ok=True)

    doc = pymupdf.open(pdf_path)
    total = len(doc) if max_pages is None else min(max_pages, len(doc))
    results = []

    for i in range(total):
        page_number = i + 1
        cache_file = os.path.join(cache_dir, f"page_{page_number:04d}.md")

        if os.path.exists(cache_file):
            with open(cache_file, encoding="utf-8") as f:
                raw = f.read()
        else:
            image_bytes = doc[i].get_pixmap(dpi=200).tobytes("jpeg")
            raw = None
            for attempt in range(3):
                try:
                    raw = parse_page_image(image_bytes, page_number)["raw_markdown"]
                    break
                except Exception as e:
                    print(f"  ⚠ page {page_number} attempt {attempt + 1} failed: {e}")
                    time.sleep(2 * (attempt + 1))
            if raw is None:
                print(f"  ✗ page {page_number} failed after retries, skipping")
                continue
            with open(cache_file, "w", encoding="utf-8") as f:
                f.write(raw)

        cleaned = clean_markdown(raw)
        print(f"Parsed page {page_number}/{total}")
        results.append({
            "page_number": page_number,
            "raw_markdown": raw,
            "markdown": cleaned,
            "is_suspect": len(cleaned.strip()) < 20,
        })

    doc.close()
    return results

def clean_markdown(raw_text: str) -> str:
    text = re.sub(r"<x_[\d.]+>", "", raw_text)
    text = re.sub(r"<y_[\d.]+>", "", text)
    text = re.sub(r"<class_[\w-]+>", "", text)  # now matches hyphenated classes too
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def pdf_to_page_images(pdf_path: str) -> list[bytes]:
    """Render each PDF page to a JPEG image (as bytes)."""
    doc = pymupdf.open(pdf_path)
    images = []
    for page in doc:
        pix = page.get_pixmap(dpi=200)  # 200 dpi is a reasonable balance of quality vs size
        images.append(pix.tobytes("jpeg"))
    doc.close()
    return images


def parse_page_image(image_bytes: bytes, page_number: int) -> dict:
    headers = {
        "Authorization": f"Bearer {NVIDIA_API_KEY}",
        "Accept": "application/json",
    }
    files = {
        "document": (f"page_{page_number}.jpg", image_bytes, "image/jpeg"),
        "options": (None, json.dumps({"decoding": {"max_output_tokens": 4096}}), "application/json"),
    }

    response = requests.post(PARSE_MODEL_URL, headers=headers, files=files)
    response.raise_for_status()
    result = response.json()

    raw_markdown = result.get("content", "")
    cleaned_markdown = clean_markdown(raw_markdown)

    return {
        "page_number": page_number,
        "raw_markdown": raw_markdown,       # keep the raw version too — useful for debugging later
        "markdown": cleaned_markdown,        # this is what chunk.py will actually use
        "is_suspect": len(cleaned_markdown.strip()) < 20,
    }