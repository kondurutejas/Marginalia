"""Text chunking with overlap and source metadata."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.config import get_settings
from app.services.pdf_parser import ParsedDocument

logger = logging.getLogger(__name__)


@dataclass
class Chunk:
    text: str
    document_id: str
    filename: str
    page_number: int
    chunk_index: int


def chunk_document(
    parsed: ParsedDocument,
    document_id: str,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[Chunk]:
    """Split a parsed document into overlapping text chunks.

    Each chunk retains a reference to the source file and page number.
    Chunks that cross page boundaries are attributed to the page where
    they begin.
    """
    settings = get_settings()
    size = chunk_size or settings.chunk_size
    overlap = chunk_overlap or settings.chunk_overlap

    if overlap >= size:
        raise ValueError("chunk_overlap must be less than chunk_size")

    chunks: list[Chunk] = []
    global_index = 0

    for page in parsed.text_pages:
        text = page.text
        if not text:
            continue

        start = 0
        while start < len(text):
            end = start + size

            # Try to break at a sentence or word boundary
            if end < len(text):
                # Look back from `end` for a good break point
                for sep in ("\n\n", "\n", ". ", " "):
                    bp = text.rfind(sep, start + size // 2, end)
                    if bp != -1:
                        end = bp + len(sep)
                        break

            chunk_text = text[start:end].strip()

            if chunk_text:
                chunks.append(
                    Chunk(
                        text=chunk_text,
                        document_id=document_id,
                        filename=parsed.filename,
                        page_number=page.page_number,
                        chunk_index=global_index,
                    )
                )
                global_index += 1

            # Advance with overlap
            start = max(start + 1, end - overlap)

    logger.info(
        "Chunked %s into %d chunks from %d text pages",
        parsed.filename,
        len(chunks),
        len(parsed.text_pages),
    )
    return chunks
