"""PDF parsing with PyMuPDF — extracts text per page, handles scanned/empty pages."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

import fitz  # PyMuPDF

logger = logging.getLogger(__name__)


@dataclass
class PageContent:
    page_number: int  # 1-indexed
    text: str
    has_text: bool


@dataclass
class ParsedDocument:
    filename: str
    pages: list[PageContent] = field(default_factory=list)
    total_pages: int = 0
    skipped_pages: int = 0

    @property
    def text_pages(self) -> list[PageContent]:
        return [p for p in self.pages if p.has_text]


def parse_pdf(file_path: str | Path) -> ParsedDocument:
    """Parse a PDF file and extract text from each page.

    Handles scanned or empty pages gracefully by marking them
    but continuing with any textual pages.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    result = ParsedDocument(filename=path.name)

    try:
        doc = fitz.open(str(path))
    except Exception as exc:
        raise ValueError(f"Could not open PDF: {exc}") from exc

    result.total_pages = len(doc)

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        page_number = page_idx + 1

        try:
            text = page.get_text("text").strip()
        except Exception:
            logger.warning("Failed to extract text from page %d of %s", page_number, path.name)
            text = ""

        has_text = bool(text and len(text) > 10)  # ignore near-empty extractions

        if not has_text:
            result.skipped_pages += 1

        result.pages.append(
            PageContent(page_number=page_number, text=text, has_text=has_text)
        )

    doc.close()

    if not result.text_pages:
        logger.warning(
            "No extractable text in %s (%d pages). "
            "It may be a scanned document without OCR.",
            path.name,
            result.total_pages,
        )

    return result
