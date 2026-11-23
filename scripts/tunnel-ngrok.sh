#!/usr/bin/env bash
# Tunnel ngrok gratuit : pas de coupure à 60 min (contrairement à Pinggy).
#
# - URL stable entre deux redémarrages si le domaine statique **attribué** par
#   ngrok est utilisé (https://dashboard.ngrok.com/domains). En gratuit, ngrok
#   ne permet PAS de choisir un sous-domaine personnalisé (ERR_NGROK_313).
# - Le jeton d'authentification doit être configuré une fois :
#       ngrok config add-authtoken <TOKEN>
#   (ce dépôt utilise .run/bin/ngrok.exe si présent, sinon `ngrok` du PATH).
#
# Usage : bash scripts/tunnel-ngrok.sh
#         NGROK_DOMAIN=<domaine-attribué>.ngrok-free.app bash scripts/tunnel-ngrok.sh
set -uo pipefail

PORT="${PORT:-3000}"
DOMAIN="${NGROK_DOMAIN:-}"
if [ -x ".run/bin/ngrok.exe" ]; then
  NGROK=".run/bin/ngrok.exe"
elif command -v ngrok >/dev/null 2>&1; then
  NGROK="ngrok"
else
  echo "✗ ngrok introuvable. Installer : https://ngrok.com/download"
  exit 1
fi

mkdir -p .run
args=(http "$PORT" --log=stdout --log-format=logfmt)
if [ -n "$DOMAIN" ]; then
  args+=(--url "https://$DOMAIN")
fi

echo "→ Tunnel ngrok vers http://localhost:${PORT}$([ -n "$DOMAIN" ] && echo " (domaine $DOMAIN)")…"
"$NGROK" "${args[@]}" > .run/ngrok.log 2>&1 &
NGROK_PID=$!
echo "$NGROK_PID" > .run/ngrok.pid

url=""
for _ in $(seq 1 25); do
  url=$(grep -Eo 'https://[A-Za-z0-9.-]+\.ngrok(-free)?\.(app|dev)' .run/ngrok.log | head -1 || true)
  [ -n "$url" ] && break
  sleep 1
done

if [ -n "$url" ]; then
  printf '%s\n' "$url" > .run/tunnel.url
  echo "URL publique : $url"
  echo "(écrite dans .run/tunnel.url — Ctrl+C pour fermer)"
else
  echo "✗ URL non détectée. Journaux :"
  tail -20 .run/ngrok.log
fi

wait "$NGROK_PID" || true
