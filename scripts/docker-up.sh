#!/usr/bin/env bash
# Démarre la stack Docker SANS le profil ollama, puis vérifie le login.
#
#   bash scripts/docker-up.sh            # jars + dist déjà compilés (recommandé)
#   bash scripts/docker-up.sh full       # compilation Maven dans Docker (lourd)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
MODE="${1:-prebuilt}"

get_env() {
  [ -f .env ] || return 0
  grep -E "^$1=" .env | tail -1 | cut -d= -f2- | tr -d '\r'
}
GW="$(get_env GATEWAY_HOST_PORT)"; GW="${GW:-8088}"
WEB="$(get_env FRONTEND_HOST_PORT)"; WEB="${WEB:-3000}"

command -v docker >/dev/null || { echo "✗ docker introuvable"; exit 1; }

free_gb=$(( $(df -Pk . | awk 'NR==2 {print $4}') / 1024 / 1024 ))
if [ "$free_gb" -lt 8 ]; then
  echo "✗ Seulement ${free_gb} Go libres : le build Docker a besoin de ~8 Go."
  echo "  docker builder prune -af && docker image prune -af"
  exit 1
fi

if curl -sf -m 2 http://localhost:8085/actuator/health >/dev/null 2>&1; then
  echo "⚠ La stack locale tourne encore (gateway 8085) : elle bloque le port 3000."
  echo "  Arrêtez-la d'abord : bash scripts/stop-local.sh"
  exit 1
fi

FILES=(-f docker-compose.yml)
if [ "$MODE" = "prebuilt" ]; then
  for module in auth-service ticket-service knowledge-base-service notification-service api-gateway; do
    [ -f "services/${module}/target/${module}-1.0.0.jar" ] || {
      echo "✗ jar manquant pour ${module}. Lancez : mvn -DskipTests package"; exit 1; }
  done
  [ -f frontend/dist/index.html ] || {
    echo "✗ frontend/dist manquant. Lancez : (cd frontend && npm ci && npm run build)"; exit 1; }
  FILES+=(-f docker-compose.prebuilt.yml)
fi

echo "→ Build + démarrage (profil core uniquement, aucune image Ollama)…"
docker compose "${FILES[@]}" --profile core up -d --build --remove-orphans
echo

echo "→ Attente de la passerelle sur http://localhost:${GW} …"
ready=0
for _ in $(seq 1 60); do
  code="$(curl -s -o /dev/null -w '%{http_code}' -m 3 "http://localhost:${GW}/actuator/health" || true)"
  if [ "$code" = "200" ]; then ready=1; break; fi
  sleep 5
done
if [ "$ready" != "1" ]; then
  echo "✗ Passerelle non prête. Diagnostic :"
  bash scripts/docker-doctor.sh
  exit 1
fi

echo "✓ Passerelle prête."
bash scripts/docker-doctor.sh

cat <<EOF

Accès :
  Frontend : http://localhost:${WEB}
  Gateway  : http://localhost:${GW}   (PAS 8085 : c'est le port du mode local)
  IA       : http://localhost:${AI_HOST_PORT:-8001}
EOF
