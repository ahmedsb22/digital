#!/usr/bin/env bash
# Vérification complète de SmartDesk depuis WSL ou Git Bash.
#
# - vérifie les conteneurs, PostgreSQL, Redis, Kafka, Zipkin, Prometheus, Grafana ;
# - vérifie les healthchecks HTTP ;
# - lance scripts/full_check.py (CRUD, RAG, agent, notifications).
#
# Usage :
#   cd /mnt/c/Users/user/Desktop/futur1
#   bash scripts/wsl_full_check.sh
#
# Variables :
#   GATEWAY_URL   défaut http://127.0.0.1:8088
#   AI_URL        défaut http://127.0.0.1:8001
#   SKIP_INFRA=1  ne vérifie que l'API (si Docker est déjà inspecté autrement)
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

GATEWAY_URL="${GATEWAY_URL:-http://127.0.0.1:8088}"
AI_URL="${AI_URL:-http://127.0.0.1:8001}"
PYTHON="${PYTHON:-$ROOT/.venv/Scripts/python.exe}"
[ -x "$PYTHON" ] || PYTHON="python3"
FAIL=0

ok()   { printf '  ✓ %s\n' "$1"; }
bad()  { printf '  ✗ %s\n' "$1"; FAIL=$((FAIL + 1)); }
check_code() {
  local label="$1" url="$2" expected="${3:-200}" code
  code=$(curl -sS -o /tmp/smartdesk_check_body -w '%{http_code}' --max-time 15 "$url" 2>/dev/null || echo 000)
  if [ "$code" = "$expected" ]; then ok "$label (HTTP $code)"; else bad "$label (HTTP $code au lieu de $expected)"; fi
}

# Docker peut être natif (WSL/Linux) ou accessible via la commande wsl (Git Bash).
# Ne pas se fier à `command -v docker` sous Git Bash : le client Windows peut
# exister sans le plugin compose ou sans le bon contexte.
if [ -n "${WSL_DISTRO_NAME:-}" ] || [ "$(uname -s)" = "Linux" ]; then
  DC() { docker compose "$@"; }
  DEXEC() { docker exec "$@"; }
else
  WSL_PROJECT="${WSL_PROJECT:-/mnt/c/Users/user/Desktop/futur1}"
  # Git Bash convertit sinon /mnt/c/... et /opt/... en chemins Windows.
  DC() { MSYS_NO_PATHCONV=1 wsl -e bash -c 'cd "$1" || exit; shift; docker compose "$@"' _ "$WSL_PROJECT" "$@"; }
  DEXEC() { MSYS_NO_PATHCONV=1 wsl -e bash -c 'docker exec "$@"' _ "$@"; }
fi

echo "== 1. Healthchecks HTTP =="
check_code "frontend" "http://127.0.0.1:3000/"
check_code "gateway" "${GATEWAY_URL}/actuator/health"
check_code "auth-service" "http://127.0.0.1:8081/actuator/health"
check_code "ticket-service" "http://127.0.0.1:8082/actuator/health"
check_code "knowledge-base-service" "http://127.0.0.1:8083/actuator/health"
check_code "notification-service" "http://127.0.0.1:8084/actuator/health"
check_code "service IA" "${AI_URL}/api/ai/health"
check_code "Zipkin" "http://127.0.0.1:9411/health"
check_code "Prometheus" "http://127.0.0.1:9090/-/healthy"
check_code "Grafana" "http://127.0.0.1:3001/api/health"

if [ "${SKIP_INFRA:-0}" != "1" ]; then
  echo
  echo "== 2. Conteneurs et bases =="
  if DC ps --status running >/tmp/smartdesk_dc_ps 2>/dev/null; then
    running=$(grep -c 'Up' /tmp/smartdesk_dc_ps || true)
    if [ "$running" -ge 13 ]; then ok "$running conteneurs démarrés"; else bad "seulement $running conteneurs démarrés"; fi
  else
    bad "docker compose ps indisponible"
  fi

  if DEXEC smartdesk-redis-1 redis-cli ping 2>/dev/null | grep -q PONG; then
    ok "Redis répond PONG"
  else
    bad "Redis ne répond pas"
  fi

  if DEXEC smartdesk-kafka-1 /opt/kafka/bin/kafka-topics.sh \
      --bootstrap-server localhost:9092 --list 2>/dev/null | grep -qx 'ticket-events'; then
    ok "topic Kafka ticket-events présent"
  else
    bad "topic Kafka ticket-events absent"
  fi

  if curl -sS --max-time 10 http://127.0.0.1:9411/api/v2/services 2>/dev/null \
      | grep -q 'api-gateway'; then
    ok "traces Zipkin visibles (api-gateway)"
  else
    bad "aucune trace Zipkin api-gateway"
  fi

  if curl -sS --max-time 10 http://127.0.0.1:9090/api/v1/targets 2>/dev/null \
      | "$PYTHON" -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if all(t["health"]=="up" for t in d["data"]["activeTargets"]) else 1)' 2>/dev/null; then
    ok "toutes les cibles Prometheus sont UP"
  else
    bad "une cible Prometheus est DOWN"
  fi

  dbs=$(DEXEC smartdesk-postgres-1 psql -U support -d postgres -t -A \
      -c "select datname from pg_database where datname in ('auth_db','ticket_db','kb_db','notification_db','ai_db') order by 1" 2>/dev/null | tr -d '\r')
  if [ "$(printf '%s\n' "$dbs" | grep -c '_db')" -eq 5 ]; then
    ok "les 5 bases PostgreSQL existent"
  else
    bad "bases PostgreSQL incomplètes : $dbs"
  fi
fi

echo
echo "== 3. Scénario API complet =="
if GATEWAY_URL="$GATEWAY_URL" "$PYTHON" scripts/full_check.py; then
  ok "CRUD + RAG + agent + notifications"
else
  bad "scénario API complet"
fi

echo
if [ "$FAIL" -eq 0 ]; then
  echo "✅ Vérification complète réussie."
  exit 0
fi
echo "❌ $FAIL vérification(s) en échec."
exit 1
