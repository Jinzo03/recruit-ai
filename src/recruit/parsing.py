from pathlib import Path

import pymupdf
from docx import Document


def _read_pdf(path: Path) -> str:
    """Extract selectable text from a PDF with PyMuPDF's native text engine.

    This intentionally does not OCR scanned/image-only pages; callers can detect those
    documents from the empty result and request a searchable PDF instead.
    """
    with pymupdf.open(path) as document:
        if document.needs_pass:
            raise ValueError(f"PDF is password-protected: {path.name}")
        return "\n".join(page.get_text("text", sort=True) or "" for page in document).strip()


def read_document(path: str) -> str:
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        return _read_pdf(p)
    if suffix == ".docx":
        return "\n".join(par.text for par in Document(str(p)).paragraphs).strip()
    if suffix in {".txt", ".md"}:
        return p.read_text(encoding="utf-8").strip()
    raise ValueError(f"Unsupported file type: {suffix}")
