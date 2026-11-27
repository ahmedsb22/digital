"""Accès PostgreSQL / pgvector (psycopg 3) + migrations versionnées façon Flyway.

Les migrations SQL versionnées (`V1__*.sql`, `V2__*.sql`, …) sont appliquées
dans l'ordre et tracées dans `flyway_schema_history`, comme Flyway. Cela rend
`ai_db` reproductible et auditable sans dépendance Java (le service IA est en
Python) : chaque version n'est appliquée qu'une fois, avec son checksum.
"""
from __future__ import annotations

import hashlib
import logging
import re
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import psycopg

from .config import settings

log = logging.getLogger(__name__)

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_VERSION_RE = re.compile(r"^V(\d+)__.*\.sql$")


@contextmanager
def connection() -> Iterator[psycopg.Connection]:
    conn = psycopg.connect(settings.database_url, autocommit=True, connect_timeout=3)
    try:
        yield conn
    finally:
        conn.close()


def _ensure_history(cur: psycopg.Cursor) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS flyway_schema_history (
            installed_rank  SERIAL PRIMARY KEY,
            version         VARCHAR(50) NOT NULL,
            description     VARCHAR(200) NOT NULL,
            script          VARCHAR(500) NOT NULL,
            checksum        BIGINT,
            installed_on    TIMESTAMPTZ NOT NULL DEFAULT now(),
            execution_time  INTEGER NOT NULL DEFAULT 0,
            success         BOOLEAN NOT NULL
        )
        """
    )


def _checksum(text: str) -> int:
    # Flyway stocke un entier signé 32 bits (CRC32). On utilise crc32 pour rester
    # compatible en esprit ; la valeur exacte n'a d'importance que pour la trace.
    import zlib

    return zlib.crc32(text.encode("utf-8")) & 0xFFFFFFFF


def _discover() -> list[tuple[int, str, Path]]:
    migrations: list[tuple[int, str, Path]] = []
    if not MIGRATIONS_DIR.exists():
        return migrations
    for file in MIGRATIONS_DIR.iterdir():
        match = _VERSION_RE.match(file.name)
        if not match:
            continue
        version = int(match.group(1))
        migrations.append((version, file.name, file))
    migrations.sort(key=lambda item: item[0])
    return migrations


def run_migrations() -> None:
    """Applique les migrations versionnées manquantes (façon Flyway)."""
    discovered = _discover()
    if not discovered:
        log.warning("Aucune migration trouvée dans %s", MIGRATIONS_DIR)
        return
    with connection() as conn:
        with conn.cursor() as cur:
            _ensure_history(cur)
            cur.execute("SELECT version FROM flyway_schema_history WHERE success = true")
            applied = {row[0] for row in cur.fetchall()}
            for version, name, file in discovered:
                version_str = str(version)
                if version_str in applied:
                    continue
                sql = file.read_text(encoding="utf-8")
                # On retire le commentaire de version (-- Vn …) pour l'exécution.
                statements = [s.strip() for s in sql.split(";") if s.strip()]
                try:
                    for statement in statements:
                        cur.execute(statement)
                    cur.execute(
                        """
                        INSERT INTO flyway_schema_history
                            (version, description, script, checksum, execution_time, success)
                        VALUES (%s, %s, %s, %s, %s, true)
                        """,
                        (version_str, name, name, _checksum(sql), 0),
                    )
                    log.info("Migration appliquée : %s", name)
                except Exception as exc:
                    # On journalise sans bloquer les migrations suivantes : une vue
                    # (V3) doit être créée même si une étape antérieure a échoué.
                    log.error("Échec de la migration %s : %s", name, exc)
                    try:
                        cur.execute(
                            """
                            INSERT INTO flyway_schema_history
                                (version, description, script, checksum, execution_time, success)
                            VALUES (%s, %s, %s, %s, %s, false)
                            """,
                            (version_str, name, name, _checksum(sql), 0),
                        )
                    except Exception:
                        pass


def init_schema() -> None:
    """Prépare le schéma : migrations versionnées + index vectoriel HNSW."""
    run_migrations()
    with connection() as conn:
        with conn.cursor() as cur:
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


# Alias historique : main.py appelle run_governance_migration() au démarrage.
def run_governance_migration() -> None:
    run_migrations()