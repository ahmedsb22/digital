#!/usr/bin/env bash
# Matérialise l'entrepôt en local (natif) : crée smartdesk_dw + dblink, puis dbt.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# Port PostgreSQL hôte (mode local : 5433 dans .env, sinon 5432).
PORT="$(sed -n 's/^POSTGRES_HOST_PORT=//p' .env 2>/dev/null | tr -d '\r' | tail -1)"
PORT="${PORT:-5432}"

echo "📦 Installation de la plateforme data…"

# Créer la base DW + extension dblink (nécessaire aux modèles staging).
PGPASSWORD=support_pass psql -h localhost -p "$PORT" -U support -d postgres \
  -c "CREATE DATABASE smartdesk_dw;" 2>/dev/null || true
PGPASSWORD=support_pass psql -h localhost -p "$PORT" -U support -d smartdesk_dw \
  -c "CREATE EXTENSION IF NOT EXISTS dblink;" 2>/dev/null || true

pip install dbt-postgres

cd data-platform/dbt
DBT_PORT="$PORT" DBT_LOOP=0 bash run_dbt.sh

echo "✅ Plateforme data prête"
echo "   Metabase : http://localhost:3030 (profil docker: docker compose --profile data up -d)"
echo "   Données  : smartdesk_dw.marts.mart_roi_daily"