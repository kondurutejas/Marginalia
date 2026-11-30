"""File handling utilities — validation, sanitization, storage."""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path

from app.config import get_settings

# Only allow PDF uploads
ALLOWED_MIME_TYPES = {"application/pdf"}
ALLOWED_EXTENSIONS = {".pdf"}

# PDF magic bytes
PDF_MAGIC = b"%PDF"


def sanitize_filename(filename: str) -> str:
    """Remove unsafe characters from a filename."""
    # Strip directory components
    name = os.path.basename(filename)
    # Replace anything that isn't alphanumeric, dash, underscore, or dot
    name = re.sub(r"[^\w\-.]", "_", name)
    # Collapse multiple underscores
    name = re.sub(r"_+", "_", name)
    # Ensure it ends with .pdf
    if not name.lower().endswith(".pdf"):
        name += ".pdf"
    return name


def generate_storage_filename(original: str) -> str:
    """Generate a unique storage filename to prevent collisions."""
    ext = Path(original).suffix.lower() or ".pdf"
    return f"{uuid.uuid4().hex}{ext}"


def validate_file_type(content_type: str | None, first_bytes: bytes) -> bool:
    """Validate that an upload is actually a PDF.

    Checks both the declared MIME type and the file magic bytes.
    """
    # Check MIME type if provided
    if content_type and content_type not in ALLOWED_MIME_TYPES:
        return False

    # Check magic bytes
    if not first_bytes.startswith(PDF_MAGIC):
        return False

    return True


def get_upload_path(storage_filename: str) -> Path:
    """Return the full path where an upload should be stored."""
    settings = get_settings()
    return settings.upload_path / storage_filename


def validate_file_size(size: int) -> bool:
    settings = get_settings()
    return 0 < size <= settings.max_upload_bytes
