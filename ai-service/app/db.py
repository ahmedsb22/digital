"""Accès PostgreSQL / pgvector (psycopg 3)."""
from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Iterator

import psycopg

from .config import settings

log = logging.getLogger(__name__)

SCHEMA_STATEMENTS = [
    "CREATE EXTENSION IF NOT EXISTS vector",
    """
    CREATE TABLE IF NOT EXISTS documents (
        doc_id      UUID PRIMARY KEY,
        title       TEXT NOT NULL,
        category    TEXT NOT NULL,
        filename    TEXT,
        chunk_count INTEGER NOT NULL DEFAULT 0,
        provider    TEXT,
        created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS chunks (
        id          BIGSERIAL PRIMARY KEY,
        doc_id      UUID NOT NULL,
        chunk_index INTEGER NOT NULL,
        content     TEXT NOT NULL,
        embedding   vector(1024) NOT NULL,
        doc_title   TEXT NOT NULL,
        category    TEXT NOT NULL,
        provider    TEXT NOT NULL,
        created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
        UNIQUE (doc_id, chunk_index)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks (doc_id)",
    "CREATE INDEX IF NOT EXISTS idx_chunks_provider ON chunks (provider)",
    """
    CREATE TABLE IF NOT EXISTS chat_sessions (
        id         UUID PRIMARY KEY,
        user_id    TEXT NOT NULL,
        title      TEXT,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS chat_messages (
        id         BIGSERIAL PRIMARY KEY,
        session_id UUID NOT NULL REFERENCES chat_sessions (id) ON DELETE CASCADE,
        role       TEXT NOT NULL,
        content    TEXT NOT NULL,
        sources    JSONB,
        latency_ms INTEGER,
        created_at TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_chat_messages_session ON chat_messages (session_id, created_at)",
]


@contextmanager
def connection() -> Iterator[psycopg.Connection]:
    conn = psycopg.connect(settings.database_url, autocommit=True, connect_timeout=3)
    try:
        yield conn
    finally:
        conn.close()


def init_schema() -> None:
    with connection() as conn:
        with conn.cursor() as cur:
            for statement in SCHEMA_STATEMENTS:
                cur.execute(statement)
            try:
                cur.execute(
                    "CREATE INDEX IF NOT EXISTS idx_chunks_embedding ON chunks "
                    "USING hnsw (embedding vector_cosine_ops)"
                )
                log.info("Index HNSW disponible pour la recherche vectorielle")
            except Exception as exc:  # extension ancienne : repli sans index approximatif
                log.warning("Index HNSW indisponible (%s), recherche exacte utilisée", exc)


def database_ready() -> bool:
    try:
        with connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                return cur.fetchone()[0] == 1
    except Exception as exc:
        log.warning("Base de données indisponible : %s", exc)
        return False

def run_governance_migration() -> None:
    from pathlib import Path
    migration_path = Path(__file__).parent / "migrations" / "V1__llm_governance.sql"
    if not migration_path.exists():
        return
    sql = migration_path.read_text(encoding="utf-8")
    with connection() as conn:
        with conn.cursor() as cur:
            for statement in sql.split(";"):
                statement = statement.strip()
                if statement:
                    try:
                        cur.execute(statement)
                    except Exception:
                        pass  # Ignore si déjà existant
