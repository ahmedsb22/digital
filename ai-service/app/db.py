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
import time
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


def _split_statements(sql: str) -> list[str]:
    """Découpe un script SQL en instructions exécutables.

    Contrairement à un `split(";")` naïf, ce découpage respecte :
      - les commentaires `--` et `/* ... */` (un `;` dans un commentaire ne
        coupe pas l'instruction — c'était la cause racine des échecs V2/V3) ;
      - les chaînes entre guillemets simples (échappement `''`) ;
      - les identifiants entre guillemets doubles (échappement `""`) ;
      - les chaînes dollar-quotées (`$$ ... $$`, `$tag$ ... $tag$`).

    Les commentaires sont retirés du résultat : seules les instructions SQL
    non vides sont renvoyées.
    """
    statements: list[str] = []
    buf: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        # Commentaire de ligne : -- ... jusqu'à la fin de ligne
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            i += 2
            while i < n and sql[i] != "\n":
                i += 1
            continue
        # Commentaire de bloc : /* ... */
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            i += 2
            while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                i += 1
            i += 2
            continue
        # Chaîne entre guillemets simples
        if ch == "'":
            buf.append(ch)
            i += 1
            while i < n:
                c = sql[i]
                buf.append(c)
                if c == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        buf.append(sql[i + 1])
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            continue
        # Identifiant entre guillemets doubles
        if ch == '"':
            buf.append(ch)
            i += 1
            while i < n:
                c = sql[i]
                buf.append(c)
                if c == '"':
                    if i + 1 < n and sql[i + 1] == '"':
                        buf.append(sql[i + 1])
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            continue
        # Chaîne dollar-quotée : $tag$ ... $tag$
        if ch == "$":
            match = re.match(r"\$[A-Za-z_0-9]*\$", sql[i:])
            if match:
                tag = match.group(0)
                buf.append(tag)
                i += len(tag)
                end = sql.find(tag, i)
                if end == -1:  # balise fermante absente : on prend le reste
                    buf.append(sql[i:])
                    i = n
                else:
                    buf.append(sql[i:end])
                    buf.append(tag)
                    i = end + len(tag)
                continue
        # Fin d'instruction
        if ch == ";":
            statement = "".join(buf).strip()
            if statement:
                statements.append(statement)
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    statement = "".join(buf).strip()
    if statement:
        statements.append(statement)
    return statements


def run_migrations() -> None:
    """Applique les migrations versionnées (façon Flyway).

    Chaque version n'est appliquée qu'une fois : celles déjà marquées
    `success = true` dans `flyway_schema_history` sont ignorées. Chaque
    instruction est exécutée séparément ; en cas d'erreur, l'instruction
    fautive est journalisée, la version est marquée `success = false`, et les
    versions suivantes continuent de s'appliquer. L'historique conserve une
    seule ligne par version (upsert sans doublon).
    """
    discovered = _discover()
    if not discovered:
        log.warning("Aucune migration trouvée dans %s", MIGRATIONS_DIR)
        return
    with connection() as conn:
        with conn.cursor() as cur:
            _ensure_history(cur)
            cur.execute("SELECT version, success FROM flyway_schema_history")
            history = {row[0]: row[1] for row in cur.fetchall()}
            for version, name, file in discovered:
                version_str = str(version)
                if history.get(version_str) is True:
                    log.debug("Migration déjà appliquée : %s", name)
                    continue
                sql = file.read_text(encoding="utf-8")
                statements = _split_statements(sql)
                started = time.monotonic()
                success = True
                for statement in statements:
                    try:
                        cur.execute(statement)
                    except Exception as exc:
                        success = False
                        log.error(
                            "Échec de la migration %s (version %s) sur l'instruction :\n%s\nErreur : %s",
                            name,
                            version_str,
                            statement,
                            exc,
                        )
                        break
                execution_time = int((time.monotonic() - started) * 1000)
                # Upsert : une seule ligne par version, jamais de doublon.
                cur.execute(
                    "DELETE FROM flyway_schema_history WHERE version = %s",
                    (version_str,),
                )
                cur.execute(
                    """
                    INSERT INTO flyway_schema_history
                        (version, description, script, checksum, execution_time, success)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (version_str, name, name, _checksum(sql), execution_time, success),
                )
                if success:
                    log.info(
                        "Migration appliquée : %s (%d instruction(s), %d ms)",
                        name,
                        len(statements),
                        execution_time,
                    )
                else:
                    log.error(
                        "Migration échouée : %s (version %s) — les versions suivantes sont poursuivies",
                        name,
                        version_str,
                    )


def init_schema() -> None:
    """Prépare le schéma : migrations versionnées + objets critiques + index HNSW."""
    run_migrations()
    _ensure_objects()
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


# Vue temps réel (ADR 0004) créée indépendamment du découpage des fichiers de
# migration : filet de sécurité garantissant la présence de `v_roi_daily` à
# chaque démarrage. La migration V3 reste la source canonique ; ce bloc ne doit
# plus être la raison du succès.
_ROI_VIEW_SQL = """
CREATE VIEW v_roi_daily AS
WITH calls AS (
    SELECT DATE(created_at) AS report_date,
           COUNT(*) AS total_calls,
           COUNT(*) FILTER (WHERE status = 'ok') AS successful_calls,
           COUNT(*) FILTER (WHERE status <> 'ok') AS failed_calls,
           COALESCE(SUM(prompt_tokens), 0) AS total_prompt_tokens,
           COALESCE(SUM(output_tokens), 0) AS total_output_tokens,
           COALESCE(SUM(cost_usd), 0) AS total_cost_usd,
           ROUND(AVG(latency_ms)::numeric, 1) AS avg_latency_ms
    FROM llm_calls
    GROUP BY DATE(created_at)
),
fb AS (
    SELECT DATE(created_at) AS report_date,
           COUNT(*) FILTER (WHERE rating = 1) AS positive_feedback,
           COUNT(*) FILTER (WHERE rating = -1) AS negative_feedback
    FROM feedback
    GROUP BY DATE(created_at)
)
SELECT COALESCE(c.report_date, f.report_date) AS report_date,
       COALESCE(c.total_calls, 0) AS total_calls,
       COALESCE(c.successful_calls, 0) AS successful_calls,
       COALESCE(c.failed_calls, 0) AS failed_calls,
       COALESCE(c.total_prompt_tokens, 0) AS total_prompt_tokens,
       COALESCE(c.total_output_tokens, 0) AS total_output_tokens,
       COALESCE(c.total_cost_usd, 0) AS total_cost_usd,
       COALESCE(c.avg_latency_ms, 0) AS avg_latency_ms,
       COALESCE(f.positive_feedback, 0) AS positive_feedback,
       COALESCE(f.negative_feedback, 0) AS negative_feedback,
       (COALESCE(f.positive_feedback, 0) * 0.5 * 25 - COALESCE(c.total_cost_usd, 0)) AS estimated_net_value
FROM calls c
FULL OUTER JOIN fb f ON c.report_date = f.report_date
"""


def _ensure_objects() -> None:
    """Crée les objets critiques (colonne + vue) sans dépendre du runner versionné.

    Filet de sécurité uniquement : les migrations V2/V3 doivent s'appliquer
    seules. On (re)crée la vue via DROP + CREATE pour être robuste même si une
    version antérieure de `v_roi_daily` existait avec des colonnes différentes.
    """
    with connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "ALTER TABLE llm_calls ADD COLUMN IF NOT EXISTS is_synthetic "
                "BOOLEAN NOT NULL DEFAULT false"
            )
            cur.execute("DROP VIEW IF EXISTS v_roi_daily")
            cur.execute(_ROI_VIEW_SQL)
    log.info("Objets critiques garantis (is_synthetic, v_roi_daily)")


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