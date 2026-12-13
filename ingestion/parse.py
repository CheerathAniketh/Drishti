import json
import requests
import pymupdf  # pymupdf
import re
from config import NVIDIA_API_KEY, PARSE_MODEL_URL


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

def parse_pdf(pdf_path: str) -> list[dict]:
    """Full PDF -> list of per-page parsed results."""
    images = pdf_to_page_images(pdf_path)
    results = []
    for i, image_bytes in enumerate(images, start=1):
        print(f"Parsing page {i}/{len(images)}...")
        page_result = parse_page_image(image_bytes, page_number=i)
        if page_result["is_suspect"]:
            print(f"  ⚠ page {i} looks suspiciously short, flagging for review")
        results.append(page_result)
    return results