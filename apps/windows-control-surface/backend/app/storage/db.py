from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.paths import sqlite_path
from app.storage.orm import Base

_engine = None
_SessionLocal: sessionmaker | None = None


def init_db(db_path: str | None = None, *, force: bool = False) -> None:
    global _engine, _SessionLocal
    # A caller that supplied an explicit database (notably pytest's isolated
    # temporary database) owns that process-level configuration. Application
    # startup must not silently replace it with the production SQLite file.
    if db_path is None and _SessionLocal is not None and not force:
        return
    url = f"sqlite:///{db_path or sqlite_path()}"
    _engine = create_engine(url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(_engine)
    _SessionLocal = sessionmaker(bind=_engine, expire_on_commit=False)


def _ensure_initialized() -> None:
    if _SessionLocal is None:
        init_db()


@contextmanager
def session_scope() -> Iterator[Session]:
    _ensure_initialized()
    assert _SessionLocal is not None
    session = _SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_session() -> Iterator[Session]:
    """FastAPI dependency."""
    with session_scope() as session:
        yield session
