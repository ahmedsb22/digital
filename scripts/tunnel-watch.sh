#!/usr/bin/env bash
# Superviseur de tunnel Pinggy : garde la démo accessible en continu en
# relançant automatiquement une nouvelle session quand les 60 min sont écoulées.
#
# Usage : bash scripts/tunnel-watch.sh          (PORT=3000 par défaut)
#         Ctrl+C pour arrêter.
#
# L'URL courante est publiée dans .run/tunnel.url (nouvelle URL à chaque session,
# car le plan gratuit Pinggy ne permet pas d'URL persistante).
set -uo pipefail

PORT="${PORT:-3000}"
LOG="${TUNNEL_LOG:-.run/tunnel-watch.log}"
mkdir -p "$(dirname "$LOG")" .run
: > "$LOG"

cleanup() {
  echo
  echo "→ Arrêt du superviseur…"
  if [ -f .run/tunnel-watch-ssh.pid ]; then
    kill "$(cat .run/tunnel-watch-ssh.pid)" 2>/dev/null || true
    rm -f .run/tunnel-watch-ssh.pid
  fi
  exit 0
}
trap cleanup INT TERM

echo "→ Superviseur de tunnel actif vers http://localhost:${PORT}."
echo "  Journal : $LOG — URL courante : .run/tunnel.url"

while true; do
  started=$(date '+%Y-%m-%d %H:%M:%S')
  echo "[$started] ouverture de la session (60 min max)…" >> "$LOG"

  ssh -o StrictHostKeyChecking=no -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes \
    -T -p 443 -R0:localhost:"$PORT" a.pinggy.io > "$LOG.ssh" 2>&1 &
  ssh_pid=$!
  echo "$ssh_pid" > .run/tunnel-watch-ssh.pid

  url=""
  for _ in $(seq 1 40); do
    if ! kill -0 "$ssh_pid" 2>/dev/null; then break; fi
    url=$(grep -Eo 'https://[A-Za-z0-9.-]+\.(free\.pinggy\.net|run\.pinggy-free\.link|pinggy\.net)' "$LOG.ssh" | tail -1 || true)
    [ -n "$url" ] && break
    sleep 1
  done

  if [ -n "$url" ]; then
    printf '%s\n' "$url" > .run/tunnel.url
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] URL publique : $url" >> "$LOG"
    echo "✓ $(date '+%H:%M:%S') — $url"
  else
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] aucune URL obtenue" >> "$LOG"
    tail -5 "$LOG.ssh" >> "$LOG" 2>/dev/null || true
  fi

  wait "$ssh_pid" 2>/dev/null || true
  rm -f .run/tunnel-watch-ssh.pid
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] session terminée, relance dans 5 s" >> "$LOG"
  sleep 5
done
