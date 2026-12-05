"""The engine and session factory the service opens its plans from."""

import os
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# The path the compose stack mounts as `api-data`; `DATABASE_URL` replaces it anywhere else.
DEFAULT_DATABASE_URL = "sqlite:///./data/app.db"


def database_url() -> str:
    """The database the process was pointed at, falling back to the local file."""
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def build_engine(url: str | None = None) -> Engine:
    """Open an engine; a memory database keeps one connection so every session sees it."""
    target = url or database_url()
    connect_args = {"check_same_thread": False}
    if ":memory:" in target:
        return create_engine(target, connect_args=connect_args, poolclass=StaticPool)
    return create_engine(target, connect_args=connect_args)


def build_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Sessions that keep their loaded values after a commit, for callers building a response."""
    return sessionmaker(bind=engine, expire_on_commit=False)


@contextmanager
def session_scope(factory: sessionmaker[Session]) -> Iterator[Session]:
    """One transaction per block: commit on success, roll back on the way out of a failure."""
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
