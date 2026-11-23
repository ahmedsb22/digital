#!/usr/bin/env bash
# Chien de garde de l'URL publique — garde TOUTE la chaîne en vie :
#   1. si le superviseur serve-public.sh est mort, il le relance ;
#   2. si la stack locale (127.0.0.1:3000) est indisponible (maintenance),
#      il ne touche pas au tunnel : l'URL reste la même ;
#   3. si l'URL publique ne répond plus 3 fois de suite alors que la stack
#      locale va bien, il tue cloudflared ; le superviseur le relance et
#      publie la nouvelle URL dans .run/tunnel.url.
#
# Usage : bash scripts/watchdog-public.sh   (tourne en continu)
set -uo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
mkdir -p .run
LOG=.run/watchdog.log
fails=0

echo "=== chien de garde démarré $(date '+%Y-%m-%d %H:%M:%S') ===" >> "$LOG"

while true; do
  # 1. Le superviseur doit tourner (il relance cloudflared à chaque arrêt).
  # Vérification par fichier PID + kill -0 : pgrep -f n'est pas fiable sous Git Bash.
  sup_pid=""
  [ -f .run/serve-public.pid ] && sup_pid=$(cat .run/serve-public.pid)
  if [ -z "$sup_pid" ] || ! kill -0 "$sup_pid" 2>/dev/null; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') superviseur absent → relance" >> "$LOG"
    nohup bash scripts/serve-public.sh >> .run/tunnel-task.log 2>&1 &
    sleep 20
  fi

  # 2. Stack locale indisponible ? Le tunnel n'est pas en cause.
  # 127.0.0.1 explicite : sous Windows « localhost » peut résoudre en ::1 et expirer.
  if ! curl -sf -m 5 -o /dev/null http://127.0.0.1:3000 && \
     ! curl -sf -m 5 -o /dev/null http://localhost:3000; then
    echo "$(date '+%Y-%m-%d %H:%M:%S') stack locale indisponible — tunnel conservé" >> "$LOG"
    fails=0
    sleep 60
    continue
  fi

  # 3. L'URL publique répond-elle ?
  url=""
  [ -f .run/tunnel.url ] && url=$(cat .run/tunnel.url)
  if [ -n "$url" ] && curl -sf -m 15 -o /dev/null "$url"; then
    if [ "$fails" -gt 0 ]; then
      echo "$(date '+%Y-%m-%d %H:%M:%S') URL rétablie : $url" >> "$LOG"
    fi
    fails=0
  else
    fails=$((fails + 1))
    echo "$(date '+%Y-%m-%d %H:%M:%S') échec $fails/3 sur ${url:-<aucune URL>}" >> "$LOG"
    if [ "$fails" -ge 3 ]; then
      echo "$(date '+%Y-%m-%d %H:%M:%S') URL morte → redémarrage de cloudflared" >> "$LOG"
      if [ -f .run/cloudflared.pid ]; then
        kill "$(cat .run/cloudflared.pid)" 2>/dev/null || true
      fi
      # Filet de sécurité : tuer tout cloudflared orphelin restant (Git Bash :
      # pkill -f n'est pas fiable, on utilise taskkill).
      taskkill //F //IM cloudflared.exe >/dev/null 2>&1 || true
      fails=0
      sleep 10
    fi
  fi
  sleep 60
done