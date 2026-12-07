"""SQLAlchemy database engine, session management, and SQLite foreign-key enforcement."""

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all EventScribe ORM models."""


def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """Ensure SQLite enforces foreign key constraints and ON DELETE cascades."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create a configured SQLAlchemy engine for SQLite."""
    url = database_url or get_settings().effective_database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    db_engine = create_engine(url, connect_args=connect_args, future=True)
    if url.startswith("sqlite"):
        event.listen(db_engine, "connect", _enable_sqlite_foreign_keys)
    return db_engine


engine = create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and close it cleanly."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_sqlite_parent_dir(target_engine: Engine) -> None:
    """Create parent directories for file-backed SQLite databases (e.g. Render disk mounts)."""
    try:
        parsed = make_url(str(target_engine.url))
    except Exception:
        return
    if parsed.drivername.startswith("sqlite") and parsed.database and parsed.database != ":memory:":
        Path(parsed.database).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def init_db(target_engine: Engine | None = None) -> None:
    """Import all ORM models and create tables if they do not exist."""
    import app.models  # noqa: F401  Ensure all models are registered on Base.metadata

    chosen_engine = target_engine or engine
    _ensure_sqlite_parent_dir(chosen_engine)
    Base.metadata.create_all(bind=chosen_engine)
