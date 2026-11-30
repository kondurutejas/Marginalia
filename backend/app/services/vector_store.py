"""ChromaDB vector store with persistence and per-user isolation."""

from __future__ import annotations

import logging

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import get_settings
from app.services.chunker import Chunk

logger = logging.getLogger(__name__)

_chroma_client: chromadb.ClientAPI | None = None


def get_chroma_client() -> chromadb.ClientAPI:
    global _chroma_client
    if _chroma_client is None:
        settings = get_settings()
        _chroma_client = chromadb.PersistentClient(
            path=settings.chroma_persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False),
        )
    return _chroma_client


def _collection_name(user_id: str) -> str:
    """Each user gets their own Chroma collection for data isolation."""
    return f"user_{user_id}"


def store_chunks(
    user_id: str,
    chunks: list[Chunk],
    embeddings: list[list[float]],
) -> int:
    """Store embedded chunks in the user's Chroma collection.

    Returns the number of chunks stored.
    """
    client = get_chroma_client()
    collection = client.get_or_create_collection(
        name=_collection_name(user_id),
        metadata={"hnsw:space": "cosine"},
    )

    ids = [f"{c.document_id}_{c.chunk_index}" for c in chunks]
    documents = [c.text for c in chunks]
    metadatas = [
        {
            "document_id": c.document_id,
            "filename": c.filename,
            "page_number": c.page_number,
            "chunk_index": c.chunk_index,
        }
        for c in chunks
    ]

    # Chroma upsert in batches of 500
    batch_size = 500
    for i in range(0, len(ids), batch_size):
        end = i + batch_size
        collection.upsert(
            ids=ids[i:end],
            documents=documents[i:end],
            embeddings=embeddings[i:end],
            metadatas=metadatas[i:end],
        )

    logger.info("Stored %d chunks for user %s", len(ids), user_id)
    return len(ids)


def query_vectors(
    user_id: str,
    query_embedding: list[float],
    n_results: int = 10,
    document_ids: list[str] | None = None,
) -> list[dict]:
    """Query the user's vector collection. Optionally filter by document_ids."""
    client = get_chroma_client()

    try:
        collection = client.get_collection(name=_collection_name(user_id))
    except Exception:
        return []

    where_filter = None
    if document_ids:
        if len(document_ids) == 1:
            where_filter = {"document_id": document_ids[0]}
        else:
            where_filter = {"document_id": {"$in": document_ids}}

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        where=where_filter,
        include=["documents", "metadatas", "distances"],
    )

    hits: list[dict] = []
    if results and results["ids"] and results["ids"][0]:
        for idx, doc_id in enumerate(results["ids"][0]):
            hits.append(
                {
                    "id": doc_id,
                    "text": results["documents"][0][idx],
                    "metadata": results["metadatas"][0][idx],
                    "distance": results["distances"][0][idx],
                }
            )

    return hits


def delete_document_vectors(user_id: str, document_id: str) -> None:
    """Remove all vectors for a specific document from the user's collection."""
    client = get_chroma_client()
    try:
        collection = client.get_collection(name=_collection_name(user_id))
        # Get all IDs with this document_id prefix
        results = collection.get(where={"document_id": document_id})
        if results["ids"]:
            collection.delete(ids=results["ids"])
            logger.info("Deleted %d vectors for document %s", len(results["ids"]), document_id)
    except Exception as exc:
        logger.warning("Could not delete vectors for document %s: %s", document_id, exc)
