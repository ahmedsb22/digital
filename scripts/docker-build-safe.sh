#!/usr/bin/env bash
# Build Docker « prudent » : vérifie l'espace, construit un service à la fois et
# réutilise les jars/Vite déjà compilés (docker-compose.prebuilt.yml).
#
#   bash scripts/docker-build-safe.sh
#
# Objectif : éviter que WSL/Docker Desktop soit tué par un build parallèle trop
# gourmand en RAM/disque (5 images Java + IA + Kafka + PostgreSQL).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

MIN_FREE_GB="${MIN_FREE_GB:-8}"
free_kb="$(df -Pk . | awk 'NR==2 {print $4}')"
free_gb=$((free_kb / 1024 / 1024))
echo "Espace libre : ${free_gb} Go (minimum ${MIN_FREE_GB} Go)"
if [ "$free_gb" -lt "$MIN_FREE_GB" ]; then
  cat <<EOF
✗ Espace insuffisant pour construire les images.

Libérez de l'espace avant de relancer :
  docker image rm -f ollama/ollama:latest 2>/dev/null || true
  docker builder prune -af
  docker image prune -af
  docker system df

Le build complet demande ~6–8 Go (postgres, Kafka, JRE, Python, images applicatives).
EOF
  exit 1
fi

for module in auth-service ticket-service knowledge-base-service notification-service api-gateway; do
  jar="services/${module}/target/${module}-1.0.0.jar"
  if [ ! -f "$jar" ]; then
    echo "✗ $jar absent. Lancez d'abord : mvn -DskipTests package"
    exit 1
  fi
done
if [ ! -f frontend/dist/index.html ]; then
  echo "✗ frontend/dist absent. Lancez d'abord : (cd frontend && npm ci && npm run build)"
  exit 1
fi

# Un seul build à la fois : c'est ce qui évite l'OOM de WSL.
export COMPOSE_PARALLEL_LIMIT=1
COMPOSE=(docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml --profile core)

echo "→ Récupération des images de base (une par une)…"
for image_service in postgres kafka; do
  "${COMPOSE[@]}" pull "$image_service" || true
done

echo "→ Construction séquentielle des services…"
for service in auth-service ticket-service knowledge-base-service \
               notification-service api-gateway ai-assistant-service frontend; do
  echo "  • $service"
  "${COMPOSE[@]}" build "$service"
done

echo "→ Démarrage…"
"${COMPOSE[@]}" up -d
"${COMPOSE[@]}" ps

cat <<'EOF'

Vérifications :
  curl -s http://localhost:8001/api/ai/health
  curl -s http://localhost:8088/actuator/health
  curl -s -o /dev/null -w '%{http_code}\n' http://localhost:3000

Si WSL se ferme encore :
  dmesg | grep -i -E 'oom|killed process'
  free -h
  df -h /
EOF
