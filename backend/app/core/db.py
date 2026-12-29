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
#
# TCP keepalives close the remaining hole, and they are the one that actually
# froze real work. connect_timeout only bounds the *handshake*; pool_pre_ping
# only detects a socket the peer has already FINed. Neither covers a connection
# that dies **mid-query** with the FIN lost: the server sits "idle in
# transaction" waiting for a command, the client blocks forever in recv(), and
# the whole run - an ingestion sweep, an entity extraction over 700 records -
# silently stops making progress with ~2s of CPU and no error anywhere.
# Keepalives make the kernel give up on that half-open socket (10s x 3 after 30s
# idle), so the query raises instead of hanging and the worker reports a failure
# an operator can act on. Verified while diagnosing a stalled extraction sweep.
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    future=True,
    connect_args={
        "connect_timeout": 10,
        "keepalives": 1,
        "keepalives_idle": 30,
        "keepalives_interval": 10,
        "keepalives_count": 3,
    },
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