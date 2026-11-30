"""Embedding service — local sentence-transformers or OpenAI API."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod

import numpy as np

from app.config import get_settings

logger = logging.getLogger(__name__)

# Cache for the singleton embedding model
_embedding_model = None


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        ...

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        ...

    @property
    @abstractmethod
    def dimension(self) -> int:
        ...


class LocalEmbedding(EmbeddingProvider):
    """sentence-transformers running locally on CPU."""

    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer

        logger.info("Loading local embedding model: %s", model_name)
        self._model = SentenceTransformer(model_name)
        self._dim = self._model.get_sentence_embedding_dimension()

    def embed(self, texts: list[str]) -> list[list[float]]:
        embeddings = self._model.encode(texts, show_progress_bar=False, normalize_embeddings=True)
        return embeddings.tolist()

    def embed_query(self, text: str) -> list[float]:
        return self.embed([text])[0]

    @property
    def dimension(self) -> int:
        return self._dim


class OpenAIEmbedding(EmbeddingProvider):
    """OpenAI-compatible embedding API."""

    def __init__(self, model_name: str, api_key: str, base_url: str | None = None):
        import httpx

        self._model = model_name
        self._api_key = api_key
        self._base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self._client = httpx.Client(timeout=60.0)
        self._dim = 1536  # text-embedding-3-small default

    def _request(self, texts: list[str]) -> list[list[float]]:
        response = self._client.post(
            f"{self._base_url}/embeddings",
            json={"model": self._model, "input": texts},
            headers={"Authorization": f"Bearer {self._api_key}"},
        )
        response.raise_for_status()
        data = response.json()["data"]
        # Sort by index to maintain order
        data.sort(key=lambda x: x["index"])
        return [d["embedding"] for d in data]

    def embed(self, texts: list[str]) -> list[list[float]]:
        # Batch in groups of 100 to stay within API limits
        all_embeddings: list[list[float]] = []
        for i in range(0, len(texts), 100):
            batch = texts[i : i + 100]
            all_embeddings.extend(self._request(batch))
        return all_embeddings

    def embed_query(self, text: str) -> list[float]:
        return self.embed([text])[0]

    @property
    def dimension(self) -> int:
        return self._dim


def get_embedding_provider() -> EmbeddingProvider:
    """Return a cached embedding provider based on configuration."""
    global _embedding_model

    if _embedding_model is not None:
        return _embedding_model

    settings = get_settings()

    if settings.embedding_provider == "local":
        _embedding_model = LocalEmbedding(settings.embedding_model)
    elif settings.embedding_provider == "openai":
        if not settings.embedding_api_key:
            raise ValueError("EMBEDDING_API_KEY is required when using OpenAI embeddings")
        _embedding_model = OpenAIEmbedding(
            model_name=settings.embedding_model or "text-embedding-3-small",
            api_key=settings.embedding_api_key,
        )
    else:
        raise ValueError(f"Unknown embedding provider: {settings.embedding_provider}")

    return _embedding_model
