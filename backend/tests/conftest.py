"""Pytest fixtures providing isolated temporary SQLite database and TestClient."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure test environment before importing app/database
os.environ["BRAILLEX_ENV"] = "test"
os.environ["BRAILLEX_SECRET_KEY"] = "test-secret-key-for-braillex-automated-suite-123456"

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.config import settings
from backend.database import SessionLocal, init_db
from backend.main import app
from backend.models import Base, User, UserProfile, UserSettings
from backend.utils.security import hash_password


@pytest.fixture(scope="session", autouse=True)
def setup_test_environment(tmp_path_factory):
    """Isolate storage directories and reset database for the test session."""
    tmp_root = tmp_path_factory.mktemp("braillex_test")
    settings.UPLOADS_DIR = tmp_root / "uploads"
    settings.GENERATED_DIR = tmp_root / "generated"
    settings.TEMP_DIR = tmp_root / "temp"
    settings.DATABASE_DIR = tmp_root / "db"
    settings.ensure_directories()

    from backend import database as db_mod
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    test_db_url = f"sqlite:///{(settings.DATABASE_DIR / 'test_braillex.db').as_posix()}"
    db_mod.engine = create_engine(test_db_url, connect_args={"check_same_thread": False})
    db_mod.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=db_mod.engine)
    Base.metadata.drop_all(bind=db_mod.engine)
    init_db()
    yield


@pytest.fixture()
def client():
    """Return FastAPI TestClient."""
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db_session():
    """Return a clean SQLAlchemy session using the test SessionLocal."""
    from backend import database as db_mod

    db = db_mod.SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def admin_token(db_session) -> str:
    """Create or fetch a test admin user and return a valid JWT token."""
    from backend.utils.security import create_access_token

    admin = db_session.query(User).filter(User.email == "testadmin@braillex.local").first()
    if not admin:
        admin = User(
            username="testadmin",
            email="testadmin@braillex.local",
            hashed_password=hash_password("AdminPass123!"),
            role="admin",
            is_active=True,
        )
        db_session.add(admin)
        db_session.flush()
        db_session.add(UserProfile(user_id=admin.id, full_name="Test Admin"))
        db_session.add(UserSettings(user_id=admin.id))
        db_session.commit()
        db_session.refresh(admin)
    return create_access_token(admin.id, admin.role)
