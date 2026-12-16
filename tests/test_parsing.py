import sys
from pathlib import Path

import pymupdf
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from recruit.parsing import read_document  # noqa: E402


def _create_pdf(path: Path, pages: list[str], *, password: str | None = None):
    pdf = pymupdf.open()
    for text in pages:
        page = pdf.new_page()
        page.insert_text((72, 72), text)
    options = {}
    if password:
        options = {
            "encryption": pymupdf.PDF_ENCRYPT_AES_256,
            "user_pw": password,
            "owner_pw": "owner-password",
        }
    pdf.save(path, **options)
    pdf.close()


def test_pymupdf_extracts_text_across_multiple_pdf_pages(tmp_path):
    path = tmp_path / "sample.pdf"
    _create_pdf(path, ["First page: Python and APIs", "Second page: FastAPI experience"])
    text = read_document(str(path))
    assert "First page: Python and APIs" in text
    assert "Second page: FastAPI experience" in text
    assert text.index("First page") < text.index("Second page")


def test_password_protected_pdf_fails_with_clear_message(tmp_path):
    path = tmp_path / "private.pdf"
    _create_pdf(path, ["Confidential"], password="secret")
    with pytest.raises(ValueError, match="password-protected"):
        read_document(str(path))


def test_image_only_pdf_returns_empty_text_for_caller_to_handle(tmp_path):
    path = tmp_path / "image-only.pdf"
    pdf = pymupdf.open()
    pdf.new_page()
    pdf.save(path)
    pdf.close()
    assert read_document(str(path)) == ""
