"""Tests for document endpoints and ingestion pipeline."""

import pytest
import pytest_asyncio
from httpx import AsyncClient

from tests.backend.conftest import create_sample_pdf, create_multi_page_pdf


@pytest.mark.asyncio
async def test_upload_pdf(auth_client: AsyncClient):
    pdf_bytes = create_sample_pdf("Test document content for uploading.")
    res = await auth_client.post(
        "/documents",
        files={"file": ("test.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 201
    data = res.json()
    assert data["original_filename"] == "test.pdf"
    assert data["status"] in ("pending", "processing", "completed")
    assert data["file_size"] > 0


@pytest.mark.asyncio
async def test_upload_non_pdf_rejected(auth_client: AsyncClient):
    res = await auth_client.post(
        "/documents",
        files={"file": ("test.txt", b"This is plain text", "text/plain")},
    )
    assert res.status_code == 400
    assert "PDF" in res.json()["detail"]


@pytest.mark.asyncio
async def test_upload_fake_pdf_rejected(auth_client: AsyncClient):
    # Correct MIME type but wrong content
    res = await auth_client.post(
        "/documents",
        files={"file": ("fake.pdf", b"not a pdf file at all", "application/pdf")},
    )
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_list_documents(auth_client: AsyncClient):
    # Upload a document first
    pdf_bytes = create_sample_pdf("List test document")
    await auth_client.post(
        "/documents",
        files={"file": ("list_test.pdf", pdf_bytes, "application/pdf")},
    )

    res = await auth_client.get("/documents")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert len(data["documents"]) >= 1


@pytest.mark.asyncio
async def test_get_document_status(auth_client: AsyncClient):
    pdf_bytes = create_sample_pdf("Status test document")
    upload_res = await auth_client.post(
        "/documents",
        files={"file": ("status.pdf", pdf_bytes, "application/pdf")},
    )
    doc_id = upload_res.json()["id"]

    res = await auth_client.get(f"/documents/{doc_id}/status")
    assert res.status_code == 200
    assert res.json()["id"] == doc_id
    assert res.json()["status"] in ("pending", "processing", "completed")


@pytest.mark.asyncio
async def test_delete_document(auth_client: AsyncClient):
    pdf_bytes = create_sample_pdf("Delete test document")
    upload_res = await auth_client.post(
        "/documents",
        files={"file": ("delete.pdf", pdf_bytes, "application/pdf")},
    )
    doc_id = upload_res.json()["id"]

    res = await auth_client.delete(f"/documents/{doc_id}")
    assert res.status_code == 200

    # Verify it's gone
    res2 = await auth_client.get(f"/documents/{doc_id}/status")
    assert res2.status_code == 404


@pytest.mark.asyncio
async def test_document_isolation(client: AsyncClient):
    """Users should not be able to see other users' documents."""
    # Register user A and upload a document
    await client.post(
        "/auth/register",
        json={"email": "usera@example.com", "password": "securepass123"},
    )
    pdf_bytes = create_sample_pdf("User A document")
    upload_res = await client.post(
        "/documents",
        files={"file": ("usera.pdf", pdf_bytes, "application/pdf")},
    )
    doc_a_id = upload_res.json()["id"]

    # Logout and register user B
    await client.post("/auth/logout")
    await client.post(
        "/auth/register",
        json={"email": "userb@example.com", "password": "securepass123"},
    )

    # User B should not see user A's document
    res = await client.get(f"/documents/{doc_a_id}/status")
    assert res.status_code == 404

    # User B's document list should be empty
    res2 = await client.get("/documents")
    assert res2.json()["total"] == 0


@pytest.mark.asyncio
async def test_unauthenticated_upload_rejected(client: AsyncClient):
    pdf_bytes = create_sample_pdf("Unauthorized upload")
    res = await client.post(
        "/documents",
        files={"file": ("unauth.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 401
