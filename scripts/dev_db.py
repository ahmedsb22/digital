"""Démarre un PostgreSQL local (binaires pgserver) et prépare les bases du projet.

Usage :
    .venv/Scripts/python.exe scripts/dev_db.py

Le serveur reste actif après la fin du script (cleanup_mode=None). Les informations de
connexion sont écrites dans .run/db.env pour les scripts de démarrage.
Si un serveur tourne déjà sur .pgdata, il est réutilisé (le port est aléatoire).
"""
from __future__ import annotations

import pathlib
import subprocess
import sys
import time
from urllib.parse import urlparse

import pgserver
import psycopg

DATABASES = ["auth_db", "ticket_db", "kb_db", "notification_db", "ai_db"]
ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / ".pgdata"
RUN_DIR = ROOT / ".run"
HOST = "127.0.0.1"
USER = "postgres"


def running_port() -> int | None:
    """Port du serveur déjà démarré sur DATA_DIR, ou None s'il ne répond pas."""
    pid_file = DATA_DIR / "postmaster.pid"
    if not pid_file.exists():
        return None
    lines = pid_file.read_text(encoding="utf-8", errors="replace").splitlines()
    if len(lines) < 4:
        return None
    try:
        port = int(lines[3].strip())
    except ValueError:
        return None
    try:
        with psycopg.connect(f"postgresql://{USER}@{HOST}:{port}/postgres", connect_timeout=3):
            return port
    except Exception:
        return None


def ensure_server() -> int:
    port = running_port()
    if port:
        print(f"PostgreSQL déjà démarré sur le port {port}")
        return port
    try:
        server = pgserver.get_server(DATA_DIR, cleanup_mode=None)
        return urlparse(server.get_uri()).port or 5432
    except subprocess.TimeoutExpired:
        # pg_ctl attend 10 s ; sur ce poste le premier démarrage peut être plus lent.
        for _ in range(60):
            port = running_port()
            if port:
                print(f"PostgreSQL démarré sur le port {port}")
                return port
            time.sleep(1)
        raise


def main() -> int:
    RUN_DIR.mkdir(exist_ok=True)
    port = ensure_server()

    admin_dsn = f"postgresql://{USER}@{HOST}:{port}/postgres"
    # Le serveur peut mettre quelques secondes à accepter les connexions TCP.
    deadline = time.time() + 20
    while True:
        try:
            with psycopg.connect(admin_dsn, connect_timeout=3):
                break
        except Exception:
            if time.time() >= deadline:
                raise
            time.sleep(1)
    with psycopg.connect(admin_dsn, autocommit=True) as conn:
        with conn.cursor() as cur:
            for database in DATABASES:
                cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database,))
                if cur.fetchone() is None:
                    cur.execute(f'CREATE DATABASE "{database}"')
                    print(f"Base créée : {database}")
                else:
                    print(f"Base existante : {database}")

    for database in DATABASES:
        dsn = f"postgresql://{USER}@{HOST}:{port}/{database}"
        with psycopg.connect(dsn, autocommit=True) as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
                cur.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
                version = cur.fetchone()[0]
        print(f"pgvector {version} actif sur {database}")

    env_file = RUN_DIR / "db.env"
    env_file.write_text(
        "# Généré par scripts/dev_db.py\n"
        f"export DB_HOST={HOST}\n"
        f"export DB_PORT={port}\n"
        f"export DB_USER={USER}\n"
        "export DB_PASSWORD=\n",
        encoding="utf-8",
        # Écriture explicite en LF : sous Windows, le mode texte par défaut
        # produirait des CRLF et casserait les URLs JDBC (DB_PORT="51118\r").
        newline="\n",
    )
    print(f"PostgreSQL prêt sur {HOST}:{port} ({env_file})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
