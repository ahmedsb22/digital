#!/usr/bin/env bash
# Tunnel Cloudflare gratuit, sans compte et SANS limite de durée de session
# (contrairement à Pinggy 60 min et aux sessions ngrok).
#
# L'URL https://<aléatoire>.trycloudflare.com change à chaque redémarrage ;
# elle est écrite dans .run/tunnel.url. Pour une URL stable, créer un tunnel
# nommé Cloudflare (gratuit avec un domaine) :
#     cloudflared tunnel login
#     cloudflared tunnel create smartdesk
#     cloudflared tunnel route dns smartdesk demo.example.com
#     cloudflared tunnel run --url http://localhost:3000 smartdesk
#
# Usage : bash scripts/tunnel-cloudflare.sh
#         PORT=3000 TUNNEL_LOG=.run/cloudflared.log bash scripts/tunnel-cloudflare.sh
set -uo pipefail

PORT="${PORT:-3000}"
LOG="${TUNNEL_LOG:-.run/cloudflared.log}"
if [ -x ".run/bin/cloudflared.exe" ]; then
  BIN=".run/bin/cloudflared.exe"
elif command -v cloudflared >/dev/null 2>&1; then
  BIN="cloudflared"
else
  echo "✗ cloudflared introuvable."
  echo "  Télécharger : https://github.com/cloudflare/cloudflared/releases"
  exit 1
fi

mkdir -p "$(dirname "$LOG")" .run
: > "$LOG"

# Évite les tunnels orphelins : tuer un éventuel précédent cloudflared.
if [ -f .run/cloudflared.pid ]; then
  kill "$(cat .run/cloudflared.pid)" 2>/dev/null || true
  sleep 1
fi

echo "→ Tunnel Cloudflare vers http://localhost:${PORT}…"
"$BIN" tunnel --url "http://localhost:${PORT}" --no-autoupdate \
  --protocol http2 --edge-ip-version 4 \
  --loglevel info --logfile "$LOG" >/dev/null 2>&1 &
CF_PID=$!
echo "$CF_PID" > .run/cloudflared.pid

url=""
for _ in $(seq 1 45); do
  url=$(grep -Eo 'https://[a-z0-9-]+\.trycloudflare\.com' "$LOG" | head -1 || true)
  [ -n "$url" ] && break
  sleep 1
done

if [ -n "$url" ]; then
  printf '%s\n' "$url" > .run/tunnel.url
  echo "URL publique : $url"
  echo "(écrite dans .run/tunnel.url — Ctrl+C pour fermer)"
else
  echo "✗ URL non détectée. Journaux :"
  tail -20 "$LOG" || true
fi

wait "$CF_PID" || true
echo "→ Tunnel Cloudflare fermé."
