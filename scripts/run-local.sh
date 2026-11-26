#!/usr/bin/env bash
# Démarre la plateforme SmartDesk en local (PostgreSQL pgserver, services Spring Boot,
# service IA FastAPI et frontend Vite) sans Docker.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

mkdir -p .run/logs .run/pids data/kb

if [ ! -f .run/db.env ]; then
  echo "→ Initialisation de PostgreSQL local…"
  ./.venv/Scripts/python.exe scripts/dev_db.py || exit 1
fi
# shellcheck disable=SC1091
source .run/db.env

# Charge uniquement la configuration du fournisseur LLM depuis .env (jamais commité),
# sans réexporter les ports hôtes ni les chemins propres à Docker.
if [ -f .env ]; then
  while IFS='=' read -r key value; do
    case "$key" in
      LLM_PROVIDER|LLM_API_BASE|LLM_API_MODEL|LLM_API_KEY|LLM_API_TIMEOUT_SECONDS| \
      GROQ_API_KEY|GROQ_API_BASE|GROQ_MODEL| \
      LLM_MODEL|AGENT_MODEL|REWRITE_MODEL|RERANK_MODEL|EMBED_MODEL|EMBED_DIM)
        export "$key=$value"
        ;;
    esac
  done < <(tr -d '\r' < .env | grep -E '^(LLM_|GROQ_|AGENT_MODEL|REWRITE_MODEL|RERANK_MODEL|EMBED_)' || true)
fi

export JWT_SECRET="${JWT_SECRET:-dev-secret-key-change-me-in-production-0123456789abcdef}"
export JWT_ISSUER="${JWT_ISSUER:-smartdesk}"
export INTERNAL_TOKEN="${INTERNAL_TOKEN:-internal-dev-token}"
export SPRING_DATASOURCE_USERNAME="$DB_USER"
export SPRING_DATASOURCE_PASSWORD="$DB_PASSWORD"
export AI_SERVICE_URL="http://127.0.0.1:8000"
export NOTIFICATION_SERVICE_URL="http://127.0.0.1:8084"
export KB_STORAGE_DIR="$ROOT/data/kb"
# ``localhost`` plutôt que ``127.0.0.1`` : sous Windows, 127.0.0.1:11434 peut être
# capté par le relais WSL (autres modèles) alors que l'Ollama de l'hôte écoute sur ::1.
export OLLAMA_URL="${OLLAMA_URL:-http://localhost:11434}"
export APP_SEED_ENABLED=true
export APP_KB_SEED_ENABLED=true
# Observabilité (facultative) : un Zipkin local sur 9411 reçoit les traces.
export ZIPKIN_URL="${ZIPKIN_URL:-http://localhost:9411/api/v2/spans}"
export TRACING_SAMPLE_RATE="${TRACING_SAMPLE_RATE:-1.0}"
# Cache : "simple" (mémoire) par défaut, "redis" si un Redis écoute sur 6379.
export CACHE_TYPE="${CACHE_TYPE:-simple}"
export REDIS_HOST="${REDIS_HOST:-localhost}"
export REDIS_PORT="${REDIS_PORT:-6379}"
export SERVER_PORT
export GATEWAY_PORT="${GATEWAY_PORT:-8085}"

# Limites mémoire explicites : 5 JVM + Ollama sur une machine de dev. Surchargeables
# via JAVA_OPTS si la machine dispose de plus de RAM.
export JAVA_OPTS="${JAVA_OPTS:--Xms64m -Xmx384m -Xss512k -XX:MaxMetaspaceSize=256m -XX:+UseSerialGC}"

running() { curl -sf -m 5 "$1" >/dev/null 2>&1; }

start_java() {
  local name=$1 port=$2 jar=$3 db=$4
  if running "http://127.0.0.1:${port}/actuator/health"; then
    echo "✓ ${name} déjà actif sur ${port}"
    return 0
  fi
  (
    export SERVER_PORT="$port"
    export SPRING_DATASOURCE_URL="jdbc:postgresql://${DB_HOST}:${DB_PORT}/${db}"
    nohup java $JAVA_OPTS -Duser.timezone=GMT -jar "$jar" > ".run/logs/${name}.log" 2>&1 &
    echo $! > ".run/pids/${name}.pid"
  )
  echo "→ ${name} démarre (port ${port})"
}

start_java auth-service 8081 services/auth-service/target/auth-service-1.0.0.jar auth_db
start_java ticket-service 8082 services/ticket-service/target/ticket-service-1.0.0.jar ticket_db
start_java notification-service 8084 services/notification-service/target/notification-service-1.0.0.jar notification_db
start_java knowledge-base-service 8083 services/knowledge-base-service/target/knowledge-base-service-1.0.0.jar kb_db

if ! running "http://127.0.0.1:8000/api/ai/health"; then
  (
    cd ai-service
    export DATABASE_URL="postgresql://${DB_USER}@${DB_HOST}:${DB_PORT}/ai_db"
    nohup ../.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 \
      > "../.run/logs/ai-service.log" 2>&1 &
    echo $! > "../.run/pids/ai-service.pid"
  )
  echo "→ ai-assistant-service démarre (port 8000)"
else
  echo "✓ ai-assistant-service déjà actif sur 8000"
fi

wait_for() {
  local name=$1 url=$2 log=$3
  for _ in $(seq 1 90); do
    if running "$url"; then echo "✓ ${name} prêt"; return 0; fi
    sleep 2
  done
  echo "✗ ${name} n'a pas démarré. Dernières lignes :"
  tail -30 "$log" 2>/dev/null
  return 1
}

status=0
wait_for auth-service "http://127.0.0.1:8081/actuator/health" .run/logs/auth-service.log || status=1
wait_for ticket-service "http://127.0.0.1:8082/actuator/health" .run/logs/ticket-service.log || status=1
wait_for notification-service "http://127.0.0.1:8084/actuator/health" .run/logs/notification-service.log || status=1
wait_for knowledge-base-service "http://127.0.0.1:8083/actuator/health" .run/logs/knowledge-base-service.log || status=1
wait_for ai-assistant-service "http://127.0.0.1:8000/api/ai/health" .run/logs/ai-service.log || status=1

start_java api-gateway "$GATEWAY_PORT" services/api-gateway/target/api-gateway-1.0.0.jar ""
wait_for api-gateway "http://127.0.0.1:${GATEWAY_PORT}/actuator/health" .run/logs/api-gateway.log || status=1

if ! running "http://127.0.0.1:3000"; then
  ( cd frontend && export VITE_API_PROXY="http://127.0.0.1:${GATEWAY_PORT}" && nohup npm run dev > ../.run/logs/frontend.log 2>&1 & echo $! > ../.run/pids/frontend.pid )
  echo "→ frontend démarre (port 3000)"
else
  echo "✓ frontend déjà actif sur 3000"
fi

echo
echo "Plateforme disponible :"
echo "  Frontend   http://localhost:3000"
echo "  API gateway http://localhost:${GATEWAY_PORT}"
echo "  IA         http://localhost:8000/docs"
echo "  Base       ${DB_HOST}:${DB_PORT} (utilisateur ${DB_USER})"
exit $status
