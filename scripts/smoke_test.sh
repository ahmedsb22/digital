#!/usr/bin/env bash
# Parcours fonctionnel de bout en bout via la passerelle et le frontend.
set -u
cd /mnt/c/Users/user/Desktop/futur1 || exit 1

GW="${GW:-http://127.0.0.1:8088}"
FE="${FE:-http://127.0.0.1:3000}"

echo "=== login (admin) ==="
resp="$(curl -s -m 15 -X POST "$GW/api/auth/login" -H 'Content-Type: application/json' \
  -d '{"email":"admin@smartdesk.io","password":"Admin@12345"}')"
echo "$resp" | head -c 500; echo
TOKEN="$(printf '%s' "$resp" | sed -n 's/.*"token"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p')"
if [ -z "$TOKEN" ]; then
  echo "!! pas de jeton reçu — arrêt"
  exit 1
fi

auth() { curl -s -m 15 -H "Authorization: Bearer $TOKEN" "$@"; }
code() { curl -s -o /dev/null -w '%{http_code}' -m 15 -H "Authorization: Bearer $TOKEN" "$@"; }

echo
echo "=== endpoints authentifiés (passerelle) ==="
printf '%-44s %s\n' "GET /api/auth/me" "$(code "$GW/api/auth/me")"
printf '%-44s %s\n' "GET /api/tickets" "$(code "$GW/api/tickets")"
printf '%-44s %s\n' "GET /api/kb/documents" "$(code "$GW/api/kb/documents")"
printf '%-44s %s\n' "GET /api/notifications" "$(code "$GW/api/notifications")"
printf '%-44s %s\n' "GET /api/ai/health" "$(code "$GW/api/ai/health")"

echo
echo "=== login via le frontend (proxy nginx) ==="
printf '%-44s %s\n' "POST /api/auth/login" "$(curl -s -o /dev/null -w '%{http_code}' -m 15 -X POST "$FE/api/auth/login" -H 'Content-Type: application/json' -d '{"email":"admin@smartdesk.io","password":"Admin@12345"}')"
printf '%-44s %s\n' "GET /api/auth/me (jeton)" "$(curl -s -o /dev/null -w '%{http_code}' -m 15 -H "Authorization: Bearer $TOKEN" "$FE/api/auth/me")"

echo
echo "=== création d'un ticket puis lecture ==="
ticket="$(auth -X POST "$GW/api/tickets" -H 'Content-Type: application/json' \
  -d '{"title":"Test stack Docker","description":"Vérification automatique de bout en bout","priority":"LOW","category":"AUTRE"}')"
echo "$ticket" | head -c 400; echo
tid="$(printf '%s' "$ticket" | sed -n 's/.*"id"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p')"
if [ -n "$tid" ]; then
  printf '%-44s %s\n' "GET /api/tickets/$tid" "$(code "$GW/api/tickets/$tid")"
  auth "$GW/api/tickets/$tid" | head -c 300; echo
fi

echo
echo "=== liste des tickets ==="
auth "$GW/api/tickets?size=5" | head -c 600; echo
