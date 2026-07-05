"""PDF text extraction using PyMuPDF."""

import fitz  # PyMuPDF


def extract_pages(path: str) -> list[str]:
    """Return a list of page texts (index 0 = page 1)."""
    texts: list[str] = []
    with fitz.open(path) as doc:
        for page in doc:
            texts.append((page.get_text("text") or "").strip())
    return texts
