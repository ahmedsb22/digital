#!/usr/bin/env bash
# Expose le frontend local via un tunnel SSH Pinggy gratuit (aucun compte).
# Usage : bash scripts/tunnel.sh            (PORT=3000 par défaut)
#         bash scripts/tunnel-watch.sh      (relance automatique à l'expiration)
#
# La session gratuite dure 60 min : l'URL s'affiche ci-dessous et est écrite
# dans .run/tunnel.url. Ctrl+C pour fermer.
set -euo pipefail

PORT="${PORT:-3000}"
LOG="${TUNNEL_LOG:-.run/tunnel.log}"
mkdir -p "$(dirname "$LOG")" .run

echo "→ Tunnel public vers http://localhost:${PORT} (session gratuite : 60 min)…"
echo "  L'URL https://… pinggy s'affiche ci-dessous ; Ctrl+C pour fermer."

ssh -o StrictHostKeyChecking=no -o ServerAliveInterval=30 -T \
  -p 443 -R0:localhost:"$PORT" a.pinggy.io > "$LOG" 2>&1 &
SSH_PID=$!
echo "$SSH_PID" > .run/tunnel-ssh.pid

for _ in $(seq 1 40); do
  url=$(grep -Eo 'https://[A-Za-z0-9.-]+\.(free\.pinggy\.net|run\.pinggy-free\.link|pinggy\.net)' "$LOG" | tail -1 || true)
  if [ -n "$url" ]; then
    printf '%s\n' "$url" > .run/tunnel.url
    echo
    echo "URL publique : $url"
    echo "(écrite dans .run/tunnel.url)"
    break
  fi
  sleep 1
done

if [ ! -s .run/tunnel.url ]; then
  echo "✗ Aucune URL obtenue. Dernières lignes :"
  tail -20 "$LOG" || true
fi

wait "$SSH_PID" || true
echo "→ Tunnel fermé (session expirée ou interrompue)."
