"""Shared test fixtures."""

import os
import sys
import asyncio
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

# Ensure the backend package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "backend"))

# Override settings BEFORE any app import
os.environ["SECRET_KEY"] = "test-secret-key-not-for-production"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test_data/test.db"
os.environ["CHROMA_PERSIST_DIR"] = "./test_data/chroma"
os.environ["UPLOAD_DIR"] = "./test_data/uploads"
os.environ["EMBEDDING_PROVIDER"] = "local"
os.environ["EMBEDDING_MODEL"] = "all-MiniLM-L6-v2"
os.environ["LLM_API_KEY"] = "test-key"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

from app.main import app
from app.database import init_db, engine, Base
from app.config import get_settings


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def client():
    """Provide a fresh test client with a clean database per test."""
    # Clean up any existing test data
    test_data = Path("./test_data")
    test_data.mkdir(parents=True, exist_ok=True)
    (test_data / "uploads").mkdir(parents=True, exist_ok=True)

    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    # Cleanup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def auth_client(client: AsyncClient):
    """Return a client that is already registered and logged in."""
    response = await client.post(
        "/auth/register",
        json={"email": "test@example.com", "password": "testpassword123"},
    )
    assert response.status_code == 201
    # The session cookie is set automatically on the client
    return client


def create_sample_pdf(text: str = "This is a sample document for testing.") -> bytes:
    """Create a minimal valid PDF with the given text."""
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=12)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def create_multi_page_pdf(pages: list[str]) -> bytes:
    """Create a PDF with multiple pages of text."""
    import fitz

    doc = fitz.open()
    for page_text in pages:
        page = doc.new_page()
        page.insert_text((72, 72), page_text, fontsize=11)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes
