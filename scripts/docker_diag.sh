#!/usr/bin/env bash
cd /mnt/c/Users/user/Desktop/futur1 || exit 1
echo "=== docker compose ps ==="
docker compose ps --format 'table {{.Name}}\t{{.Service}}\t{{.Status}}\t{{.Ports}}' 2>&1
echo
echo "=== ports hôte ==="
ss -ltn 2>/dev/null | grep -E ':(8080|8081|8082|8083|8084|8085|8088|8000|8001|3000|5432|5433|9092)\b' || echo none
echo
echo "=== logs auth-service (200 dernières lignes) ==="
docker compose logs --tail=200 auth-service 2>&1
echo
echo "=== inspect health auth-service ==="
docker inspect --format '{{json .State.Health}}' smartdesk-auth-service-1 2>&1
echo
echo "=== test interne auth-service ==="
docker exec smartdesk-auth-service-1 sh -c 'wget -qO- http://127.0.0.1:8081/actuator/health 2>&1 || echo WGET_FAIL' 2>&1
