"""RAG orchestrator — ties together ingestion and query pipelines."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.document import Document, IngestionStatus
from app.services.pdf_parser import parse_pdf
from app.services.chunker import chunk_document
from app.services.embeddings import get_embedding_provider
from app.services.vector_store import store_chunks, delete_document_vectors
from app.services.retriever import hybrid_retrieve, RetrievedChunk
from app.services.llm import stream_completion

logger = logging.getLogger(__name__)


async def ingest_document(document_id: str, file_path: str, db: AsyncSession) -> None:
    """Full ingestion pipeline: parse, chunk, embed, store.

    Updates the Document row's status as it progresses.
    """
    # Mark as processing
    stmt = select(Document).where(Document.id == document_id)
    result = await db.execute(stmt)
    doc = result.scalar_one_or_none()
    if not doc:
        logger.error("Document %s not found in DB", document_id)
        return

    doc.status = IngestionStatus.PROCESSING
    await db.commit()

    try:
        # 1. Parse
        parsed = parse_pdf(file_path)
        doc.page_count = parsed.total_pages

        if not parsed.text_pages:
            doc.status = IngestionStatus.COMPLETED
            doc.chunk_count = 0
            doc.error_message = "No extractable text found. The document may be scanned without OCR."
            await db.commit()
            return

        # 2. Chunk
        chunks = chunk_document(parsed, document_id=document_id)
        doc.chunk_count = len(chunks)

        if not chunks:
            doc.status = IngestionStatus.COMPLETED
            doc.error_message = "Document produced no text chunks."
            await db.commit()
            return

        # 3. Embed
        provider = get_embedding_provider()
        texts = [c.text for c in chunks]

        # Embed in batches of 64 to manage memory
        all_embeddings: list[list[float]] = []
        batch_size = 64
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            all_embeddings.extend(provider.embed(batch))

        # 4. Store in vector DB
        store_chunks(
            user_id=doc.user_id,
            chunks=chunks,
            embeddings=all_embeddings,
        )

        doc.status = IngestionStatus.COMPLETED
        doc.error_message = None
        await db.commit()

        logger.info(
            "Ingested document %s: %d pages, %d chunks",
            document_id,
            parsed.total_pages,
            len(chunks),
        )

    except Exception as exc:
        logger.exception("Ingestion failed for document %s", document_id)
        doc.status = IngestionStatus.FAILED
        doc.error_message = str(exc)[:500]
        await db.commit()


async def delete_document_data(document: Document) -> None:
    """Remove a document's vectors from the store."""
    delete_document_vectors(user_id=document.user_id, document_id=document.id)


async def query_documents(
    user_id: str,
    question: str,
    document_ids: list[str] | None = None,
    n_context: int = 6,
) -> AsyncGenerator[str, None]:
    """Full RAG query pipeline: retrieve, then stream LLM answer.

    Yields text chunks (for SSE streaming).
    The first yielded item is a JSON string with citations metadata,
    prefixed with "CITATIONS:". All subsequent yields are answer text.
    """
    import json

    # Retrieve relevant chunks
    chunks = await hybrid_retrieve(
        user_id=user_id,
        query=question,
        n_results=n_context,
        document_ids=document_ids,
    )

    if not chunks:
        yield "CITATIONS:" + json.dumps([])
        yield "I could not find any relevant passages in your uploaded documents. Please upload documents first, or try rephrasing your question."
        return

    # Build citations
    citations = [
        {
            "document_id": c.document_id,
            "filename": c.filename,
            "page": c.page_number,
            "snippet": c.text[:200],
        }
        for c in chunks
    ]

    # Yield citations first as metadata
    yield "CITATIONS:" + json.dumps(citations)

    # Build context for LLM
    context_passages = [
        {
            "text": c.text,
            "filename": c.filename,
            "page_number": c.page_number,
        }
        for c in chunks
    ]

    # Stream LLM response
    async for text_chunk in stream_completion(question, context_passages):
        yield text_chunk
