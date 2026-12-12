from pathlib import Path

from docx import Document
from pypdf import PdfReader


def read_document(path: str) -> str:
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(str(p))
        return "\n".join((page.extract_text() or "") for page in reader.pages).strip()
    if suffix == ".docx":
        return "\n".join(par.text for par in Document(str(p)).paragraphs).strip()
    if suffix in {".txt", ".md"}:
        return p.read_text(encoding="utf-8").strip()
    raise ValueError(f"Unsupported file type: {suffix}")
