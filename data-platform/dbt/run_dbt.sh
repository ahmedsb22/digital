#!/usr/bin/env bash
# Matérialise l'entrepôt (staging + marts) puis se relance périodiquement.
# Utilisé par le service `dbt-runner` (profil "data") et par setup.sh.
#
# Robustesse : l'attente de PostgreSQL est BORNÉE (DBT_WAIT_ATTEMPTS) et ne
# redirige plus la sortie vers /dev/null. On ne reste donc jamais bloqué
# silencieusement : en cas d'échec on journalise et on retente au prochain cycle.
set -uo pipefail

: "${DBT_HOST:=postgres}"
: "${DBT_USER:=support}"
: "${DBT_PASSWORD:=support_pass}"
: "${DBT_DBNAME:=smartdesk_dw}"
: "${DBT_PORT:=5432}"
: "${AI_DB_HOST:=postgres}"
: "${TICKET_DB_HOST:=postgres}"
: "${DBT_INTERVAL_SECONDS:=3600}"
# Attente bornée : 60 tentatives × 2 s = 120 s max avant de passer au cycle.
: "${DBT_WAIT_ATTEMPTS:=60}"
: "${DBT_WAIT_INTERVAL:=2}"

VARS="{ai_db_host: ${AI_DB_HOST}, ticket_db_host: ${TICKET_DB_HOST}, db_user: ${DBT_USER}, db_password: ${DBT_PASSWORD}}"

# Sonde TCP native bash (pas de dépendance externe). Repli sur pg_isready si dispo.
tcp_ok() {
  (echo > "/dev/tcp/${DBT_HOST}/${DBT_PORT}") >/dev/null 2>&1
}

# Attente bornée de PostgreSQL. Retourne 0 dès que le port répond, 1 sinon.
wait_for_postgres() {
  local attempt
  for ((attempt = 1; attempt <= DBT_WAIT_ATTEMPTS; attempt++)); do
    if command -v pg_isready >/dev/null 2>&1; then
      if pg_isready -h "${DBT_HOST}" -p "${DBT_PORT}" -U "${DBT_USER}" >/dev/null 2>&1; then
        echo "✅ PostgreSQL prêt (${DBT_HOST}:${DBT_PORT}) [pg_isready ${attempt}/${DBT_WAIT_ATTEMPTS}]"
        return 0
      fi
    elif tcp_ok; then
      echo "✅ PostgreSQL joignable (${DBT_HOST}:${DBT_PORT}) [${attempt}/${DBT_WAIT_ATTEMPTS}]"
      return 0
    fi
    echo "… en attente de PostgreSQL (${DBT_HOST}:${DBT_PORT}) ${attempt}/${DBT_WAIT_ATTEMPTS}"
    sleep "${DBT_WAIT_INTERVAL}"
  done
  echo "❌ PostgreSQL injoignable après ${DBT_WAIT_ATTEMPTS} tentatives (${DBT_HOST}:${DBT_PORT})" >&2
  return 1
}

run_once() {
  echo "▶ dbt deps"
  dbt deps --profiles-dir /dbt || { echo "❌ dbt deps a échoué" >&2; return 1; }
  echo "▶ dbt run (staging + marts)"
  dbt run --profiles-dir /dbt --vars "${VARS}" || { echo "❌ dbt run a échoué" >&2; return 1; }
  echo "▶ dbt test"
  # Les tests ne doivent pas invalider une matérialisation réussie.
  dbt test --profiles-dir /dbt --vars "${VARS}" || echo "⚠️  dbt test a signalé des erreurs (non bloquant)"
  echo "✅ Matérialisation terminée (marts à jour)"
}

if [ "${DBT_LOOP:-1}" = "1" ]; then
  # Boucle type cron : on retente à chaque cycle, sans jamais rester bloqué.
  while true; do
    if wait_for_postgres; then
      run_once || echo "⚠️  dbt a échoué, nouvelle tentative au prochain cycle"
    else
      echo "⚠️  PostgreSQL indisponible, nouvelle tentative au prochain cycle"
    fi
    sleep "${DBT_INTERVAL_SECONDS}"
  done
else
  wait_for_postgres || { echo "❌ PostgreSQL injoignable, abandon" >&2; exit 1; }
  run_once
fi