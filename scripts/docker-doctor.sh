#!/usr/bin/env bash
# Diagnostic de la stack Docker : ports réels, login via la passerelle, bases,
# migrations et logs des services en échec.
#
#   bash scripts/docker-doctor.sh
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

get_env() {
  [ -f .env ] || return 0
  grep -E "^$1=" .env | tail -1 | cut -d= -f2- | tr -d '\r'
}

GW="$(get_env GATEWAY_HOST_PORT)"; GW="${GW:-8088}"
AI="$(get_env AI_HOST_PORT)"; AI="${AI:-8001}"
WEB="$(get_env FRONTEND_HOST_PORT)"; WEB="${WEB:-3000}"
DB="$(get_env POSTGRES_HOST_PORT)"; DB="${DB:-5433}"

COMPOSE=(docker compose --profile core)

echo "=== Ports utilisés (lus dans .env) ==="
echo "frontend=$WEB  gateway=$GW  ia=$AI  postgres=$DB"
echo "Les ports 8081-8084 sont internes : ne pas les appeler directement."
echo

echo "=== Conteneurs ==="
"${COMPOSE[@]}" ps || exit 1
echo

echo "=== Login via la passerelle (le seul chemin valide) ==="
code="$(curl -s -m 15 -o /tmp/smartdesk-login.json -w '%{http_code}' \
  -X POST "http://localhost:${GW}/api/auth/login" \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@smartdesk.io","password":"Admin@12345"}' || true)"
echo "HTTP ${code:-000}"
python3 - <<'PY' 2>/dev/null || cat /tmp/smartdesk-login.json 2>/dev/null | head -c 400
import json
try:
    data = json.load(open('/tmp/smartdesk-login.json', encoding='utf-8'))
except Exception:
    print(open('/tmp/smartdesk-login.json', encoding='utf-8', errors='replace').read()[:400])
    raise SystemExit
user = data.get('user') or {}
print('token:', 'présent' if data.get('token') else 'ABSENT')
print('utilisateur:', user.get('email'), '/', user.get('role'))
if not data.get('token'):
    print('réponse:', data)
PY
echo

echo "=== Frontend et IA ==="
echo -n "frontend http://localhost:${WEB} -> "
curl -s -o /dev/null -w '%{http_code}\n' -m 5 "http://localhost:${WEB}/" || echo "injoignable"
echo -n "ia http://localhost:${AI}/api/ai/health -> "
curl -s -m 15 "http://localhost:${AI}/api/ai/health" | head -c 400 || echo "injoignable"
echo
echo

echo "=== Bases présentes ==="
"${COMPOSE[@]}" exec -T postgres psql -U support -d postgres -tAc \
  "SELECT datname FROM pg_database WHERE datname LIKE '%_db' ORDER BY 1" 2>/dev/null || \
  echo "postgres injoignable"
echo

echo "=== Migrations Flyway ==="
for database in auth_db ticket_db kb_db notification_db; do
  echo -n "${database}: "
  "${COMPOSE[@]}" exec -T postgres psql -U support -d "$database" -tAc \
    "SELECT count(*) FROM flyway_schema_history" 2>/dev/null || echo "table absente"
done
echo

echo "=== Ressources ==="
df -h / | tail -1
free -h 2>/dev/null | head -2
echo

echo "=== Logs utiles (40 dernières lignes) ==="
for service in auth-service api-gateway ai-assistant-service; do
  echo "--- ${service}"
  "${COMPOSE[@]}" logs --tail=40 "$service" 2>&1 | tail -40
done
