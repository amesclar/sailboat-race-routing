"""The engine and session factory the service opens its plans from."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# The path the compose stack mounts as `api-data`; `DATABASE_URL` replaces it anywhere else.
DEFAULT_DATABASE_URL = "sqlite:///./data/app.db"
# A SQLite file URL keeps its path after this prefix; `sqlite:////data/app.db` reads as the
# absolute `/data/app.db`, and `:memory:` has no folder at all.
FILE_PREFIX = "sqlite:///"


def database_url() -> str:
    """The database the process was pointed at, falling back to the local file."""
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


def prepare_directory(target: str) -> None:
    """Create the folder a SQLite file URL points into.

    SQLite creates the file but never the folder, so a fresh checkout would die on the default
    `sqlite:///./data/app.db`; the directory is made here rather than committed to the repository.
    """
    if not target.startswith(FILE_PREFIX) or ":memory:" in target:
        return
    Path(target[len(FILE_PREFIX) :]).parent.mkdir(parents=True, exist_ok=True)


def build_engine(url: str | None = None) -> Engine:
    """Open an engine; a memory database keeps one connection so every session sees it."""
    target = url or database_url()
    prepare_directory(target)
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
