"""Security utilities: bcrypt password hashing, JWT tokens, path safety, and upload validation."""

from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

import bcrypt
import jwt
from fastapi import HTTPException, UploadFile, status

from backend.config import settings

FILENAME_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")

ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tiff", ".tif"}
ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/tiff", "image/x-tiff"}

ALLOWED_PDF_EXTENSIONS = {".pdf"}
ALLOWED_PDF_MIMES = {"application/pdf", "application/x-pdf"}

ALLOWED_DOC_EXTENSIONS = {".pdf", ".txt", ".brf"}
ALLOWED_DOC_MIMES = {
    "application/pdf",
    "application/x-pdf",
    "text/plain",
    "application/octet-stream",
}

ALLOWED_AUDIO_EXTENSIONS = {".wav", ".ogg", ".webm", ".flac", ".mp3"}


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    pw_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(pw_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify plaintext password against stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: int, role: str, expires_delta: Optional[timedelta] = None) -> str:
    """Create signed JWT access token."""
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "jti": secrets.token_hex(12),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT access token."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc


def hash_reset_token(token: str) -> str:
    """SHA-256 hash for password reset tokens."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def sanitize_filename(filename: str) -> str:
    """Strip path components and unsafe characters from user-supplied filenames."""
    base = Path(filename or "upload").name
    cleaned = FILENAME_SAFE_RE.sub("_", base).strip("._")
    return cleaned or f"file_{uuid.uuid4().hex[:8]}"


def ensure_safe_path(base_dir: Path, target_path: Path) -> Path:
    """Prevent path traversal outside an allowed storage root."""
    resolved_base = base_dir.resolve()
    resolved_target = target_path.resolve()
    if resolved_base != resolved_target and resolved_base not in resolved_target.parents:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid file path.",
        )
    return resolved_target


def validate_magic_bytes(content: bytes, ext: str) -> bool:
    """Perform lightweight magic-byte verification for common upload types."""
    if ext == ".pdf":
        return content.startswith(b"%PDF-")
    if ext in {".jpg", ".jpeg"}:
        return content.startswith(b"\xff\xd8\xff")
    if ext == ".png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in {".tiff", ".tif"}:
        return content.startswith((b"II*\x00", b"MM\x00*"))
    return True


async def save_validated_upload(
    upload: UploadFile,
    dest_dir: Path,
    allowed_extensions: set[str],
    allowed_mimes: Optional[set[str]] = None,
    max_bytes: Optional[int] = None,
) -> tuple[str, str, Path, int, str]:
    """Validate extension, MIME type, magic bytes, and size, then write safely to disk."""
    safe_orig = sanitize_filename(upload.filename or "file")
    ext = Path(safe_orig).suffix.lower()
    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(allowed_extensions))}",
        )

    content_type = (upload.content_type or "application/octet-stream").lower().split(";")[0].strip()
    if allowed_mimes and content_type not in allowed_mimes and content_type != "application/octet-stream":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported MIME type '{content_type}'.",
        )

    limit = max_bytes or settings.MAX_UPLOAD_BYTES
    data = await upload.read()
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(data) > limit:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {limit // (1024 * 1024)} MB.",
        )

    if not validate_magic_bytes(data, ext):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File content does not match expected '{ext}' format.",
        )

    stored_name = f"{uuid.uuid4().hex}_{safe_orig}"
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = ensure_safe_path(dest_dir, dest_dir / stored_name)
    target.write_bytes(data)

    return safe_orig, stored_name, target, len(data), content_type
