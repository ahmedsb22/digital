#!/usr/bin/env bash
# Matérialise l'entrepôt (staging + marts) puis se relance périodiquement.
# Utilisé par le service `dbt-runner` (profil "data") et par setup.sh.
set -uo pipefail

: "${DBT_HOST:=postgres}"
: "${DBT_USER:=support}"
: "${DBT_PASSWORD:=support_pass}"
: "${DBT_DBNAME:=smartdesk_dw}"
: "${DBT_PORT:=5432}"
: "${AI_DB_HOST:=postgres}"
: "${TICKET_DB_HOST:=postgres}"
: "${DBT_INTERVAL_SECONDS:=3600}"

VARS="{ai_db_host: ${AI_DB_HOST}, ticket_db_host: ${TICKET_DB_HOST}, db_user: ${DBT_USER}, db_password: ${DBT_PASSWORD}}"

run_once() {
  echo "▶ dbt deps"
  dbt deps --profiles-dir /dbt || return 1
  echo "▶ dbt run (staging + marts)"
  dbt run --profiles-dir /dbt --vars "${VARS}" || return 1
  echo "▶ dbt test"
  dbt test --profiles-dir /dbt --vars "${VARS}" || true
}

if [ "${DBT_LOOP:-1}" = "1" ]; then
  # Attendre que PostgreSQL réponde (le runner peut démarrer avant l'init).
  until dbt debug --profiles-dir /dbt >/dev/null 2>&1; do
    echo "… en attente de PostgreSQL (${DBT_HOST}:${DBT_PORT})"
    sleep 5
  done
  while true; do
    run_once || echo "⚠️  dbt a échoué, nouvelle tentative au prochain cycle"
    sleep "${DBT_INTERVAL_SECONDS}"
  done
else
  run_once
fi