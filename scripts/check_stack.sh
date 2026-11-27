#!/usr/bin/env bash
# Vérifie l'état de la stack Docker SmartDesk depuis l'hôte (WSL).
set -u
cd /mnt/c/Users/user/Desktop/futur1 || exit 1

check() {
  local label="$1" url="$2"
  local code
  code="$(curl -s -o /dev/null -w '%{http_code}' -m 10 "$url" 2>/dev/null)"
  printf '%-52s %s\n' "$label" "${code:-ERR}"
}

echo "=== services Java (ports directs) ==="
check "auth        8081 /actuator/health" http://127.0.0.1:8081/actuator/health
check "ticket      8082 /actuator/health" http://127.0.0.1:8082/actuator/health
check "kb          8083 /actuator/health" http://127.0.0.1:8083/actuator/health
check "notif       8084 /actuator/health" http://127.0.0.1:8084/actuator/health
echo
echo "=== passerelle (8088) ==="
check "gateway     8088 /actuator/health" http://127.0.0.1:8088/actuator/health
check "gateway     8088 /api" http://127.0.0.1:8088/api
check "gateway     8088 /health" http://127.0.0.1:8088/health
echo "  / -> $(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' -m 10 http://127.0.0.1:8088/)"
echo
echo "=== IA (8001) ==="
check "ai          8001 /" http://127.0.0.1:8001/
check "ai          8001 /health" http://127.0.0.1:8001/health
check "ai          8001 /api/ai/health" http://127.0.0.1:8001/api/ai/health
echo
echo "=== frontend (3000) ==="
check "frontend    3000 /" http://127.0.0.1:3000/
check "frontend    3000 /api/ai/health (proxy)" http://127.0.0.1:3000/api/ai/health
echo
echo "=== login via passerelle ==="
curl -s -m 10 -X POST http://127.0.0.1:8088/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@smartdesk.io","password":"Admin123!"}' | head -c 400
echo
