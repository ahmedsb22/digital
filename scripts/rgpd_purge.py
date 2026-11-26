#!/usr/bin/env python3
"""Purge RGPD minimale et idempotente.

Par défaut : simulation (aucune écriture). Utiliser `--apply` pour exécuter.

Actions :
- supprime les jetons de réinitialisation expirés ou utilisés ;
- anonymise les tickets CLOSED/RESOLVED plus anciens que `--days` (365 par défaut) ;
- supprime les sessions de chat sans message récent au-delà de `--days`.

Usage :
    python scripts/rgpd_purge.py [--apply] [--days 365]
"""
from __future__ import annotations

import argparse
import pathlib

import psycopg


def load_env() -> dict[str, str]:
    env: dict[str, str] = {}
    path = pathlib.Path(".run/db.env")
    if not path.exists():
        raise SystemExit("`.run/db.env` absent : démarrer PostgreSQL avec scripts/dev_db.py")
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("export "):
            key, _, value = line[7:].partition("=")
            env[key] = value
    return env


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="exécute réellement les suppressions")
    parser.add_argument("--days", type=int, default=365, help="ancienneté de rétention")
    args = parser.parse_args()

    env = load_env()
    base = (
        f"postgresql://{env['DB_USER']}:{env['DB_PASSWORD']}"
        f"@{env['DB_HOST']}:{env['DB_PORT']}"
    )
    mode = "APPLIQUÉ" if args.apply else "SIMULATION"
    prefix = "" if args.apply else "-- "
    print(f"Mode : {mode} — rétention {args.days} jours")

    with psycopg.connect(f"{base}/auth_db", connect_timeout=5) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT count(*) FROM password_reset_tokens "
            "WHERE used = TRUE OR expires_at < now()"
        )
        tokens = cur.fetchone()[0]
        if args.apply:
            cur.execute(
                "DELETE FROM password_reset_tokens "
                "WHERE used = TRUE OR expires_at < now()"
            )
        print(f"{prefix}jetons de reset expirés/used : {tokens}")

    with psycopg.connect(f"{base}/ticket_db", connect_timeout=5) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT count(*) FROM tickets
            WHERE status IN ('CLOSED', 'RESOLVED')
              AND updated_at < now() - make_interval(days => %s)
              AND title <> '[anonymisé]'
            """,
            (args.days,),
        )
        tickets = cur.fetchone()[0]
        if args.apply:
            cur.execute(
                """
                UPDATE tickets
                   SET title = '[anonymisé]',
                       description = '[contenu supprimé — politique de rétention RGPD]',
                       created_by_name = 'Anonyme',
                       created_by_email = 'anonyme@invalid',
                       ai_suggestion = NULL,
                       resolution_note = NULL,
                       updated_at = now()
                 WHERE status IN ('CLOSED', 'RESOLVED')
                   AND updated_at < now() - make_interval(days => %s)
                   AND title <> '[anonymisé]'
                """,
                (args.days,),
            )
        print(f"{prefix}tickets anciens à anonymiser : {tickets}")

    with psycopg.connect(f"{base}/ai_db", connect_timeout=5) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT count(*) FROM chat_sessions s
            WHERE s.created_at < now() - make_interval(days => %s)
              AND NOT EXISTS (
                  SELECT 1 FROM chat_messages m
                  WHERE m.session_id = s.id
                    AND m.created_at >= now() - make_interval(days => %s)
              )
            """,
            (args.days, args.days),
        )
        sessions = cur.fetchone()[0]
        if args.apply:
            cur.execute(
                """
                DELETE FROM chat_sessions s
                WHERE s.created_at < now() - make_interval(days => %s)
                  AND NOT EXISTS (
                      SELECT 1 FROM chat_messages m
                      WHERE m.session_id = s.id
                        AND m.created_at >= now() - make_interval(days => %s)
                  )
                """,
                (args.days, args.days),
            )
        print(f"{prefix}conversations à purger : {sessions}")

    if not args.apply:
        print("Aucune écriture. Relancer avec --apply pour appliquer.")


if __name__ == "__main__":
    main()
