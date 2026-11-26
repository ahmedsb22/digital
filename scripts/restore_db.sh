#!/usr/bin/env bash
# Restaure un dump produit par scripts/backup_db.sh.
#   scripts/restore_db.sh .run/backups/ai_db-20261126-020000.dump [ai_db]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

DUMP="${1:-}"
if [ -z "$DUMP" ] || [ ! -f "$DUMP" ]; then
  echo "Usage : scripts/restore_db.sh <fichier.dump> [base]"; exit 1
fi
DB="${2:-$(basename "$DUMP" | sed -E 's/-[0-9]{8}-[0-9]{6}\.dump$//')}"

if [ -f .run/db.env ]; then
  # shellcheck disable=SC1091
  source .run/db.env
fi
: "${DB_HOST:=127.0.0.1}"; : "${DB_PORT:=5432}"; : "${DB_USER:=support}"; : "${DB_PASSWORD:=}"

PG_BIN="${PG_BIN:-}"
if [ -z "$PG_BIN" ]; then
  if command -v pg_restore >/dev/null 2>&1; then
    PG_BIN="$(dirname "$(command -v pg_restore)")"
  else
    PG_BIN="$ROOT/.venv/Lib/site-packages/pgserver/pginstall/bin"
  fi
fi
export PGPASSWORD="$DB_PASSWORD"

echo "⚠️  Restauration de $DUMP dans « $DB » (les objets existants seront remplacés)."
"$PG_BIN/pg_restore" --clean --if-exists --no-owner \
  -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB" "$DUMP"
echo "✓ Restauration terminée dans $DB"
