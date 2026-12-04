"""Application configuration management loaded from environment variables."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _get_or_ephemeral_secret() -> str:
    env_secret = os.getenv("BRAILLEX_SECRET_KEY", "").strip()
    if env_secret and env_secret != "replace-with-a-strong-random-secret-key-at-least-32-chars":
        return env_secret
    # Never hardcode a predictable production secret; generate a process-scoped fallback for dev
    # and persist a local dev key file inside database/ if not testing, or ephemeral in memory.
    dev_key_file = BASE_DIR / "database" / ".dev_secret_key"
    if dev_key_file.exists():
        stored = dev_key_file.read_text(encoding="utf-8").strip()
        if len(stored) >= 32:
            return stored
    generated = secrets.token_urlsafe(48)
    try:
        dev_key_file.parent.mkdir(parents=True, exist_ok=True)
        dev_key_file.write_text(generated, encoding="utf-8")
    except OSError:
        pass
    return generated


class Settings:
    """Central configuration object for BrailleX."""

    APP_NAME: str = os.getenv("BRAILLEX_APP_NAME", "BrailleX")
    ENV: str = os.getenv("BRAILLEX_ENV", "development")
    DEBUG: bool = os.getenv("BRAILLEX_DEBUG", "false").lower() == "true"

    SECRET_KEY: str = _get_or_ephemeral_secret()
    ALGORITHM: str = os.getenv("BRAILLEX_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("BRAILLEX_ACCESS_TOKEN_EXPIRE_MINUTES", "720"))

    DATABASE_DIR: Path = BASE_DIR / "database"
    STORAGE_DIR: Path = BASE_DIR / "storage"
    UPLOADS_DIR: Path = STORAGE_DIR / "uploads"
    GENERATED_DIR: Path = STORAGE_DIR / "generated"
    TEMP_DIR: Path = STORAGE_DIR / "temp"
    FRONTEND_DIR: Path = BASE_DIR / "frontend"

    DATABASE_URL: str = os.getenv(
        "BRAILLEX_DATABASE_URL",
        f"sqlite:///{(DATABASE_DIR / 'braillex.db').as_posix()}",
    )

    MAX_UPLOAD_MB: int = int(os.getenv("BRAILLEX_MAX_UPLOAD_MB", "15"))
    MAX_UPLOAD_BYTES: int = MAX_UPLOAD_MB * 1024 * 1024
    RATE_LIMIT_PER_MINUTE: int = int(os.getenv("BRAILLEX_RATE_LIMIT_PER_MINUTE", "180"))

    TESSERACT_CMD: str = os.getenv("BRAILLEX_TESSERACT_CMD", "").strip()
    DEFAULT_ADMIN_EMAIL: str = os.getenv("BRAILLEX_DEFAULT_ADMIN_EMAIL", "admin@braillex.local")
    DEFAULT_ADMIN_PASSWORD: str = os.getenv("BRAILLEX_DEFAULT_ADMIN_PASSWORD", "").strip()

    def ensure_directories(self) -> None:
        """Ensure required runtime directories exist."""
        for folder in (self.DATABASE_DIR, self.UPLOADS_DIR, self.GENERATED_DIR, self.TEMP_DIR):
            folder.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
