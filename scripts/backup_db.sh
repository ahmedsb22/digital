#!/usr/bin/env bash
# Sauvegarde logique des cinq bases SmartDesk (format custom pg_dump).
# Utilisable en cron :  0 2 * * * /opt/smartdesk/scripts/backup_db.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [ -f .run/db.env ]; then
  # shellcheck disable=SC1091
  source .run/db.env
fi

: "${DB_HOST:=127.0.0.1}"
: "${DB_PORT:=5432}"
: "${DB_USER:=support}"
: "${DB_PASSWORD:=}"

PG_BIN="${PG_BIN:-}"
if [ -z "$PG_BIN" ]; then
  if command -v pg_dump >/dev/null 2>&1; then
    PG_BIN="$(dirname "$(command -v pg_dump)")"
  else
    PG_BIN="$ROOT/.venv/Lib/site-packages/pgserver/pginstall/bin"
  fi
fi
if [ ! -x "$PG_BIN/pg_dump" ] && [ ! -x "$PG_BIN/pg_dump.exe" ]; then
  echo "✗ pg_dump introuvable (définir PG_BIN)"; exit 1
fi

OUT_DIR="${BACKUP_DIR:-$ROOT/.run/backups}"
mkdir -p "$OUT_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"
export PGPASSWORD="$DB_PASSWORD"

DATABASES=(auth_db ticket_db kb_db notification_db ai_db)
for db in "${DATABASES[@]}"; do
  target="$OUT_DIR/${db}-${STAMP}.dump"
  "$PG_BIN/pg_dump" -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" \
    --format=custom --no-owner --file="$target" "$db"
  echo "✓ $db → $target"
done

# Rétention : 7 jours par défaut (BACKUP_RETENTION_DAYS).
RETENTION="${BACKUP_RETENTION_DAYS:-7}"
find "$OUT_DIR" -maxdepth 1 -name '*.dump' -mtime "+$RETENTION" -delete
echo "Sauvegardes disponibles :"
ls -lh "$OUT_DIR"/*"$STAMP".dump
