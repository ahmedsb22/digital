#!/usr/bin/env bash
# Démarre (ou recrée) la stack Docker SmartDesk et attend que tous les
# services soient sains. À lancer depuis WSL : bash scripts/docker_up.sh
set -u
cd /mnt/c/Users/user/Desktop/futur1 || exit 1

PROFILE="${PROFILE:-core}"

echo "=== docker compose up -d --profile $PROFILE ==="
docker compose --profile "$PROFILE" up -d 2>&1 | tail -30

echo
echo "=== attente de la santé des services ==="
services="postgres kafka auth-service ticket-service knowledge-base-service notification-service ai-assistant-service api-gateway frontend"
for i in $(seq 1 60); do
  all_ok=1
  line=""
  for svc in $services; do
    cid="$(docker compose --profile "$PROFILE" ps -q "$svc" 2>/dev/null)"
    if [ -z "$cid" ]; then
      line="$line $svc:absent"
      all_ok=0
      continue
    fi
    state="$(docker inspect --format '{{.State.Status}}' "$cid" 2>/dev/null)"
    health="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}-{{end}}' "$cid" 2>/dev/null)"
    line="$line $svc:$state/$health"
    case "$health" in
      healthy|-) [ "$state" = "running" ] || all_ok=0 ;;
      *) all_ok=0 ;;
    esac
  done
  echo "[$i] $line"
  [ "$all_ok" = "1" ] && break
  sleep 5
done

echo
docker compose --profile "$PROFILE" ps --format 'table {{.Name}}\t{{.Service}}\t{{.Status}}\t{{.Ports}}'
