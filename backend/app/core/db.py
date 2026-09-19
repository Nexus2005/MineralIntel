"""Database session management.

`create_engine` does not open a connection, so importing this module is safe even
when the database is unreachable - which is deliberate: the API process must start
and report its health honestly rather than crash on boot.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# pool_pre_ping avoids handing out connections that a pooler or firewall has
# already closed, which is common with managed/serverless PostgreSQL.
# connect_timeout matters just as much: without it, a host that silently drops
# packets (rather than refusing) makes the process hang indefinitely instead of
# failing fast - observed while verifying this project.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    future=True,
    connect_args={"connect_timeout": 10},
)

SessionLocal = sessionmaker(
    bind=engine, autoflush=False, expire_on_commit=False, class_=Session
)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: yields a session and always closes it."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    """Transactional scope for scripts and ingestion workers."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()