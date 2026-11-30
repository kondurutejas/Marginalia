"""Tests for the PDF parser and chunker."""

import tempfile
from pathlib import Path

import pytest

from tests.backend.conftest import create_sample_pdf, create_multi_page_pdf

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "backend"))

from app.services.pdf_parser import parse_pdf
from app.services.chunker import chunk_document


class TestPdfParser:
    def test_parse_single_page(self, tmp_path: Path):
        content = "Hello, this is a test document with enough text to be detected."
        pdf_bytes = create_sample_pdf(content)
        pdf_path = tmp_path / "test.pdf"
        pdf_path.write_bytes(pdf_bytes)

        result = parse_pdf(pdf_path)
        assert result.total_pages == 1
        assert len(result.text_pages) == 1
        assert "test document" in result.text_pages[0].text

    def test_parse_multi_page(self, tmp_path: Path):
        pages = [
            "Page one has information about machine learning algorithms.",
            "Page two discusses neural network architectures in detail.",
            "Page three covers optimization and training strategies.",
        ]
        pdf_bytes = create_multi_page_pdf(pages)
        pdf_path = tmp_path / "multi.pdf"
        pdf_path.write_bytes(pdf_bytes)

        result = parse_pdf(pdf_path)
        assert result.total_pages == 3
        assert len(result.text_pages) == 3
        assert result.pages[0].page_number == 1
        assert result.pages[2].page_number == 3

    def test_parse_nonexistent_file(self):
        with pytest.raises(FileNotFoundError):
            parse_pdf("/nonexistent/path.pdf")

    def test_parse_invalid_file(self, tmp_path: Path):
        bad_path = tmp_path / "bad.pdf"
        bad_path.write_text("this is not a pdf")
        with pytest.raises(ValueError):
            parse_pdf(bad_path)

    def test_parse_empty_page(self, tmp_path: Path):
        """A PDF with an empty page should mark it as skipped."""
        import fitz

        doc = fitz.open()
        doc.new_page()  # empty page
        page2 = doc.new_page()
        page2.insert_text((72, 72), "This page has actual content that should be detected.", fontsize=12)
        pdf_path = tmp_path / "empty_page.pdf"
        doc.save(str(pdf_path))
        doc.close()

        result = parse_pdf(pdf_path)
        assert result.total_pages == 2
        assert result.skipped_pages >= 1
        assert len(result.text_pages) >= 1


class TestChunker:
    def test_basic_chunking(self, tmp_path: Path):
        text = "A" * 2000  # long text
        pdf_bytes = create_sample_pdf(text)
        pdf_path = tmp_path / "long.pdf"
        pdf_path.write_bytes(pdf_bytes)

        parsed = parse_pdf(pdf_path)
        chunks = chunk_document(parsed, document_id="doc123", chunk_size=500, chunk_overlap=100)

        assert len(chunks) > 1
        for chunk in chunks:
            assert chunk.document_id == "doc123"
            assert chunk.page_number == 1
            assert len(chunk.text) <= 600  # some tolerance for boundary breaking

    def test_chunk_metadata(self, tmp_path: Path):
        pages = [
            "First page content about biology and evolution theories discussed at length.",
            "Second page content about chemistry and molecular structures explained here.",
        ]
        pdf_bytes = create_multi_page_pdf(pages)
        pdf_path = tmp_path / "meta.pdf"
        pdf_path.write_bytes(pdf_bytes)

        parsed = parse_pdf(pdf_path)
        chunks = chunk_document(parsed, document_id="doc456")

        assert all(c.document_id == "doc456" for c in chunks)
        assert all(c.filename == "meta.pdf" for c in chunks)
        # Each chunk should have a valid page number
        for c in chunks:
            assert c.page_number in (1, 2)

    def test_overlap_less_than_size(self):
        """chunk_overlap must be less than chunk_size."""
        import fitz

        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Some text content here.", fontsize=12)

        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            doc.save(f.name)
            doc.close()
            parsed = parse_pdf(f.name)

        with pytest.raises(ValueError):
            chunk_document(parsed, document_id="x", chunk_size=100, chunk_overlap=100)

    def test_empty_document_produces_no_chunks(self, tmp_path: Path):
        """A document with no text pages should produce zero chunks."""
        import fitz

        doc = fitz.open()
        doc.new_page()  # empty page
        pdf_path = tmp_path / "empty.pdf"
        doc.save(str(pdf_path))
        doc.close()

        parsed = parse_pdf(pdf_path)
        chunks = chunk_document(parsed, document_id="empty")
        assert len(chunks) == 0
