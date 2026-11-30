"""Document routes — upload, list, status, delete."""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db, async_session
from app.middleware.auth import get_current_user
from app.middleware.rate_limit import limiter
from app.models.document import Document, IngestionStatus
from app.models.user import User
from app.schemas.document import (
    DocumentResponse,
    DocumentListResponse,
    DocumentStatusResponse,
    DocumentDeleteResponse,
)
from app.services.rag import ingest_document, delete_document_data
from app.utils.file_utils import (
    sanitize_filename,
    generate_storage_filename,
    validate_file_type,
    validate_file_size,
    get_upload_path,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/documents", tags=["documents"])


async def _run_ingestion(document_id: str, file_path: str) -> None:
    """Background task wrapper for document ingestion."""
    async with async_session() as db:
        await ingest_document(document_id, file_path, db)


@router.post("", response_model=DocumentResponse, status_code=201)
@limiter.limit("20/minute")
async def upload_document(
    request: Request,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Upload a PDF document for ingestion.

    The file is validated (type, size), stored to disk, and ingestion
    is started as a background task.
    """
    settings = get_settings()

    # Validate content type
    if file.content_type and file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    # Read and validate (with size guard to prevent memory exhaustion)
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    if not validate_file_size(len(content)):
        raise HTTPException(
            status_code=400,
            detail=f"File exceeds the {settings.max_upload_size_mb}MB size limit",
        )

    if not validate_file_type(file.content_type, content[:8]):
        raise HTTPException(status_code=400, detail="File is not a valid PDF")

    # Sanitize and store
    original_name = sanitize_filename(file.filename or "document.pdf")
    storage_name = generate_storage_filename(original_name)
    storage_path = get_upload_path(storage_name)

    storage_path.write_bytes(content)

    # Create DB record
    doc = Document(
        user_id=user.id,
        filename=storage_name,
        original_filename=original_name,
        file_size=len(content),
        status=IngestionStatus.PENDING,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Start background ingestion
    background_tasks.add_task(_run_ingestion, doc.id, str(storage_path))

    return doc


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List all documents owned by the current user."""
    result = await db.execute(
        select(Document)
        .where(Document.user_id == user.id)
        .order_by(Document.created_at.desc())
    )
    docs = list(result.scalars().all())
    return DocumentListResponse(documents=docs, total=len(docs))


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a single document's details."""
    result = await db.execute(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
async def get_document_status(
    document_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Check a document's ingestion progress."""
    result = await db.execute(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    return DocumentStatusResponse(
        id=doc.id,
        status=doc.status.value if hasattr(doc.status, "value") else doc.status,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        error_message=doc.error_message,
    )


@router.delete("/{document_id}", response_model=DocumentDeleteResponse)
async def delete_document(
    document_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a document, its file, and its vectors."""
    result = await db.execute(
        select(Document).where(Document.id == document_id, Document.user_id == user.id)
    )
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    # Delete vectors from ChromaDB
    await delete_document_data(doc)

    # Delete file from disk
    file_path = get_upload_path(doc.filename)
    if file_path.exists():
        file_path.unlink()

    # Delete DB record
    await db.delete(doc)
    await db.commit()

    return {"message": "Document deleted"}
