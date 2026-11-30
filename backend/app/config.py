"""Application configuration loaded from environment variables."""

from __future__ import annotations

from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Server ──────────────────────────────────────────────
    secret_key: str = "CHANGE-ME"  # WARNING: must be changed before deployment
    database_url: str = "sqlite+aiosqlite:///./data/marginalia.db"
    debug: bool = False

    # ── LLM ─────────────────────────────────────────────────
    llm_provider: str = "openai"
    llm_model_name: str = "gpt-4o-mini"
    llm_api_key: str = ""
    llm_base_url: str = ""

    # ── Embeddings ──────────────────────────────────────────
    embedding_provider: str = "local"       # "local" | "openai"
    embedding_model: str = "all-MiniLM-L6-v2"
    embedding_api_key: str = ""

    # ── Vector store ────────────────────────────────────────
    chroma_persist_dir: str = "./data/chroma"

    # ── Uploads ─────────────────────────────────────────────
    upload_dir: str = "./uploads"
    max_upload_size_mb: int = 50
    max_pages_per_document: int = 500

    # ── CORS ────────────────────────────────────────────────
    cors_origins: str = "http://localhost:5173"

    # ── Rate limits (per minute) ────────────────────────────
    rate_limit_login: int = 10
    rate_limit_upload: int = 20
    rate_limit_chat: int = 30

    # ── Chunking ────────────────────────────────────────────
    chunk_size: int = 800
    chunk_overlap: int = 200

    # ── Session ─────────────────────────────────────────────
    session_max_age_hours: int = 72

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def upload_path(self) -> Path:
        p = Path(self.upload_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
