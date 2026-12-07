"""Shared pytest fixtures for EventScribe backend tests."""

import os
from pathlib import Path

# Set test environment defaults before importing application modules
os.environ.setdefault("JWT_SECRET", "test-only-super-secret-jwt-key-32-chars")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("RATE_LIMIT_ENABLED", "true")

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import sessionmaker

from app.core.config import get_settings
from app.core.database import Base, create_db_engine, get_db
from app.core.rate_limit import reset_rate_limits
from app.main import create_app


@pytest.fixture()
def db_session(tmp_path: Path):
    """Provide an isolated SQLite database session per test."""
    db_file = tmp_path / "test_eventscribe.db"
    test_engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
        future=True,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture()
def client(db_session, monkeypatch):
    """Provide a FastAPI TestClient wired to the isolated test DB."""
    get_settings.cache_clear()
    reset_rate_limits()

    app = create_app()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
    reset_rate_limits()
    get_settings.cache_clear()
