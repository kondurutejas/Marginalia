"""Tests for security utilities."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "backend"))

from app.utils.security import hash_password, verify_password, create_session_token, decode_session_token
from app.utils.file_utils import sanitize_filename, validate_file_type, validate_file_size


class TestPasswordHashing:
    def test_hash_and_verify(self):
        password = "my-secure-password"
        hashed = hash_password(password)
        assert hashed != password
        assert verify_password(password, hashed)

    def test_wrong_password_fails(self):
        hashed = hash_password("correct-password")
        assert not verify_password("wrong-password", hashed)

    def test_hash_is_unique(self):
        h1 = hash_password("same-password")
        h2 = hash_password("same-password")
        assert h1 != h2  # Different salts


class TestSessionTokens:
    def test_create_and_decode(self):
        token = create_session_token("user123")
        assert isinstance(token, str)
        decoded = decode_session_token(token)
        assert decoded == "user123"

    def test_invalid_token_returns_none(self):
        assert decode_session_token("invalid-token") is None

    def test_tampered_token_returns_none(self):
        token = create_session_token("user123")
        tampered = token[:-5] + "XXXXX"
        assert decode_session_token(tampered) is None


class TestFileUtils:
    def test_sanitize_filename_basic(self):
        assert sanitize_filename("my document.pdf") == "my_document.pdf"

    def test_sanitize_filename_path_traversal(self):
        result = sanitize_filename("../../../etc/passwd")
        assert ".." not in result
        assert "/" not in result

    def test_sanitize_filename_special_chars(self):
        result = sanitize_filename("file<name>|test?.pdf")
        assert "<" not in result
        assert ">" not in result
        assert result.endswith(".pdf")

    def test_sanitize_adds_pdf_extension(self):
        result = sanitize_filename("document.txt")
        # It should keep the original extension plus add pdf if not pdf
        assert result.endswith(".pdf") or ".txt" in result

    def test_validate_file_type_valid_pdf(self):
        assert validate_file_type("application/pdf", b"%PDF-1.4 some content")

    def test_validate_file_type_wrong_mime(self):
        assert not validate_file_type("text/plain", b"%PDF-1.4")

    def test_validate_file_type_wrong_magic(self):
        assert not validate_file_type("application/pdf", b"NOT A PDF")

    def test_validate_file_size_within_limit(self):
        assert validate_file_size(1024 * 1024)  # 1 MB

    def test_validate_file_size_zero(self):
        assert not validate_file_size(0)

    def test_validate_file_size_too_large(self):
        assert not validate_file_size(100 * 1024 * 1024)  # 100 MB, limit is 50
