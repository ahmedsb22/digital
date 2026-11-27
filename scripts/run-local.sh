#!/usr/bin/env bash
# Démarre la plateforme SmartDesk en local (PostgreSQL, services Spring Boot,
# service IA FastAPI et frontend Vite) sans Docker.
#
# Usage :
#   bash scripts/run-local.sh
#   STOP_DOCKER=0 bash scripts/run-local.sh   # ne touche pas aux conteneurs Docker
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

mkdir -p .run/logs .run/pids data/kb

log()  { printf '%s\n' "$*"; }
ok()   { printf '✓ %s\n' "$*"; }
warn() { printf '⚠️  %s\n' "$*"; }
die()  { printf '✗ %s\n' "$*" >&2; exit 1; }

command -v java >/dev/null 2>&1 || die "java introuvable (JDK 21 requis)"

# ---------------------------------------------------------------------------
# Python : venv Linux (.venv-linux) sous WSL/Linux, venv Windows (.venv) sinon.
# ---------------------------------------------------------------------------
if [ -n "${WSL_DISTRO_NAME:-}" ] || [ "$(uname -s)" = "Linux" ]; then
  PY="$ROOT/.venv-linux/bin/python"
  [ -x "$PY" ] || PY="$ROOT/.venv/bin/python"
  [ -x "$PY" ] || PY="$(command -v python3 || true)"
else
  PY="$ROOT/.venv/Scripts/python.exe"
fi
[ -n "$PY" ] && [ -x "$PY" ] || die "Python introuvable : créez le venv Linux (bash fix-wsl.sh) ou .venv Windows"

# ---------------------------------------------------------------------------
# 0) Nettoyage : évite les doublons (Windows/WSL) et les conflits avec Docker.
#    STOP_DOCKER=0 permet de conserver les conteneurs smartdesk.
# ---------------------------------------------------------------------------
if [ "${STOP_DOCKER:-1}" = "1" ]; then
  log "→ Nettoyage des processus et conteneurs précédents…"
  bash "$ROOT/scripts/stop-local.sh" >/dev/null 2>&1 || true
fi

# ---------------------------------------------------------------------------
# 1) PostgreSQL utilisable depuis CET environnement (WSL ou Git Bash).
#    - si le serveur de .run/db.env répond en TCP, on le garde ;
#    - sinon on démarre le conteneur pgvector du compose (image déjà locale) ;
#    - dernier recours : pgserver local via scripts/dev_db.py.
#    Un pgserver Windows sur 127.0.0.1 n'est PAS joignable depuis WSL2 : c'est
#    la cause des « Connection refused » sur 8083/8000 en mode local.
# ---------------------------------------------------------------------------
tcp_ok() { (exec 3<>"/dev/tcp/$1/$2") 2>/dev/null; }

load_db_env() {
  # db.env peut contenir des CRLF (écrit par Python sous Windows) : on les retire.
  if [ -f .run/db.env ]; then
    eval "$(tr -d '\r' < .run/db.env)"
  fi
}

write_db_env() {
  cat > .run/db.env <<DBEOF
# Généré par scripts/run-local.sh
export DB_HOST=$1
export DB_PORT=$2
export DB_USER=$3
export DB_PASSWORD=$4
DBEOF
}

postgres_host_port() {
  local port=5433 value
  if [ -f .env ]; then
    value="$(tr -d '\r' < .env | sed -n 's/^POSTGRES_HOST_PORT=//p' | tail -1)"
    [ -n "$value" ] && port="$value"
  fi
  printf '%s' "$port"
}

start_docker_postgres() {
  command -v docker >/dev/null 2>&1 || return 1
  docker info >/dev/null 2>&1 || return 1
  local port
  port="$(postgres_host_port)"
  log "→ Démarrage de PostgreSQL (conteneur Docker pgvector, port ${port})…"
  docker compose -f docker-compose.yml up -d postgres >/dev/null 2>&1 || return 1
  for _ in $(seq 1 40); do
    tcp_ok 127.0.0.1 "$port" && return 0
    sleep 1
  done
  return 1
}

ensure_postgres() {
  load_db_env
  if [ -n "${DB_HOST:-}" ] && [ -n "${DB_PORT:-}" ] && tcp_ok "$DB_HOST" "$DB_PORT"; then
    ok "PostgreSQL déjà disponible sur ${DB_HOST}:${DB_PORT}"
    return 0
  fi

  if start_docker_postgres; then
    local port
    port="$(postgres_host_port)"
    write_db_env 127.0.0.1 "$port" support support_pass
    load_db_env
    ok "PostgreSQL Docker prêt sur ${DB_HOST}:${DB_PORT} (utilisateur ${DB_USER})"
    return 0
  fi

  warn "Docker indisponible : repli sur pgserver local (scripts/dev_db.py)…"
  if [ -x "$PY" ]; then
    "$PY" scripts/dev_db.py 2>&1 | tail -5 || true
    load_db_env
  fi
  for _ in $(seq 1 30); do
    if [ -n "${DB_HOST:-}" ] && [ -n "${DB_PORT:-}" ] && tcp_ok "$DB_HOST" "$DB_PORT"; then
      ok "PostgreSQL prêt sur ${DB_HOST}:${DB_PORT}"
      return 0
    fi
    sleep 1
  done
  die "PostgreSQL injoignable depuis cet environnement. Démarrez Docker Desktop ou vérifiez .run/db.env"
}

ensure_postgres

[ -n "${DB_HOST:-}" ] && [ -n "${DB_PORT:-}" ] || die ".run/db.env incomplet"
export SPRING_DATASOURCE_USERNAME="$DB_USER"
export SPRING_DATASOURCE_PASSWORD="${DB_PASSWORD:-}"

# ---------------------------------------------------------------------------
# 2) Configuration commune (LLM, JWT, URLs internes).
# ---------------------------------------------------------------------------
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
export AI_SERVICE_URL="http://127.0.0.1:8000"
export NOTIFICATION_SERVICE_URL="http://127.0.0.1:8084"
export KB_STORAGE_DIR="$ROOT/data/kb"
# ``localhost`` plutôt que ``127.0.0.1`` : sous Windows, 127.0.0.1:11434 peut être
# capté par le relais WSL alors que l'Ollama de l'hôte écoute sur ::1.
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
export REDIS_HEALTH_ENABLED=false
export MANAGEMENT_HEALTH_REDIS_ENABLED=false
export GATEWAY_PORT="${GATEWAY_PORT:-8085}"
export FRONTEND_URL="${FRONTEND_URL:-http://localhost:3000}"

# Limites mémoire explicites : 5 JVM sur une machine de dev. Surchargeables via
# JAVA_OPTS si la machine dispose de plus de RAM.
export JAVA_OPTS="${JAVA_OPTS:--Xms64m -Xmx384m -Xss512k -XX:MaxMetaspaceSize=256m -XX:+UseSerialGC}"

running() { curl -sf -m 5 "$1" >/dev/null 2>&1; }

port_busy() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

# Tue un processus résiduel qui occupe le port sans répondre correctement.
free_stale() {
  local name=$1 port=$2 jar=$3
  if port_busy "$port" && ! running "http://127.0.0.1:${port}/actuator/health"; then
    warn "${name} : port ${port} occupé par un processus non sain, arrêt…"
    pkill -f "$(basename "$jar")" 2>/dev/null || true
    for _ in $(seq 1 20); do port_busy "$port" || break; sleep 0.5; done
  fi
}

start_java() {
  local name=$1 port=$2 jar=$3 db=$4
  [ -f "$jar" ] || die "jar manquant : $jar (exécutez : bash build-wsl.sh ou mvn -DskipTests package)"

  free_stale "$name" "$port" "$jar"

  if running "http://127.0.0.1:${port}/actuator/health"; then
    ok "${name} déjà actif sur ${port}"
    return 0
  fi
  if port_busy "$port"; then
    die "port ${port} occupé par un autre programme (${name}). Lancez : bash scripts/stop-local.sh"
  fi

  (
    export SERVER_PORT="$port"
    if [ -n "$db" ]; then
      export SPRING_DATASOURCE_URL="jdbc:postgresql://${DB_HOST}:${DB_PORT}/${db}"
    fi
    nohup java $JAVA_OPTS -Duser.timezone=GMT -jar "$jar" > ".run/logs/${name}.log" 2>&1 &
    echo $! > ".run/pids/${name}.pid"
  )
  log "→ ${name} démarre (port ${port})"
}

wait_for() {
  local name=$1 url=$2 log=$3
  for _ in $(seq 1 90); do
    if running "$url"; then ok "${name} prêt"; return 0; fi
    sleep 2
  done
  warn "${name} n'a pas démarré. Dernières lignes :"
  tail -30 "$log" 2>/dev/null
  return 1
}

# ---------------------------------------------------------------------------
# 3) Démarrage des services.
# ---------------------------------------------------------------------------
status=0
start_java auth-service 8081 services/auth-service/target/auth-service-1.0.0.jar auth_db
start_java ticket-service 8082 services/ticket-service/target/ticket-service-1.0.0.jar ticket_db
start_java notification-service 8084 services/notification-service/target/notification-service-1.0.0.jar notification_db
start_java knowledge-base-service 8083 services/knowledge-base-service/target/knowledge-base-service-1.0.0.jar kb_db

wait_for auth-service "http://127.0.0.1:8081/actuator/health" .run/logs/auth-service.log || status=1
wait_for ticket-service "http://127.0.0.1:8082/actuator/health" .run/logs/ticket-service.log || status=1
wait_for notification-service "http://127.0.0.1:8084/actuator/health" .run/logs/notification-service.log || status=1
wait_for knowledge-base-service "http://127.0.0.1:8083/actuator/health" .run/logs/knowledge-base-service.log || status=1

# Service IA (FastAPI/uvicorn) — exécuté par le venv de CET environnement.
if running "http://127.0.0.1:8000/api/ai/health"; then
  ok "ai-assistant-service déjà actif sur 8000"
else
  if port_busy 8000; then
    warn "port 8000 occupé par un processus non sain, arrêt…"
    pkill -f "uvicorn app.main:app" 2>/dev/null || true
    for _ in $(seq 1 20); do port_busy 8000 || break; sleep 0.5; done
  fi
  (
    cd ai-service
    export DATABASE_URL="postgresql://${DB_USER}:${DB_PASSWORD:-}@${DB_HOST}:${DB_PORT}/ai_db"
    export PYTHONUNBUFFERED=1
    nohup "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 \
      > "../.run/logs/ai-service.log" 2>&1 &
    echo $! > "../.run/pids/ai-service.pid"
  )
  log "→ ai-assistant-service démarre (port 8000)"
fi
wait_for ai-assistant-service "http://127.0.0.1:8000/api/ai/health" .run/logs/ai-service.log || status=1

# Passerelle API
start_java api-gateway "$GATEWAY_PORT" services/api-gateway/target/api-gateway-1.0.0.jar ""
wait_for api-gateway "http://127.0.0.1:${GATEWAY_PORT}/actuator/health" .run/logs/api-gateway.log || status=1

# Frontend Vite
if running "http://127.0.0.1:3000/"; then
  ok "frontend déjà actif sur 3000"
else
  if [ ! -d frontend/node_modules ]; then
    log "→ Installation des dépendances frontend (npm ci)…"
    ( cd frontend && npm ci --no-audit --no-fund ) || warn "npm ci a échoué"
  fi
  (
    cd frontend
    export VITE_API_PROXY="http://127.0.0.1:${GATEWAY_PORT}"
    nohup npm run dev > "../.run/logs/frontend.log" 2>&1 &
    echo $! > "../.run/pids/frontend.pid"
  )
  log "→ frontend démarre (port 3000)"
fi
wait_for frontend "http://127.0.0.1:3000/" .run/logs/frontend.log || status=1

# ---------------------------------------------------------------------------
# 4) Bilan.
# ---------------------------------------------------------------------------
echo
echo "============================================================="
echo " État de la plateforme"
echo "============================================================="
check() {
  if running "$2"; then printf '  ✅ %-26s %s\n' "$1" "$3"; else printf '  ❌ %-26s %s\n' "$1" "$3"; status=1; fi
}
check "auth-service"            "http://127.0.0.1:8081/actuator/health" "http://localhost:8081"
check "ticket-service"          "http://127.0.0.1:8082/actuator/health" "http://localhost:8082"
check "knowledge-base-service"  "http://127.0.0.1:8083/actuator/health" "http://localhost:8083"
check "notification-service"    "http://127.0.0.1:8084/actuator/health" "http://localhost:8084"
check "api-gateway"             "http://127.0.0.1:${GATEWAY_PORT}/actuator/health" "http://localhost:${GATEWAY_PORT}"
check "ai-assistant-service"    "http://127.0.0.1:8000/api/ai/health" "http://localhost:8000/docs"
check "frontend"                "http://127.0.0.1:3000/" "http://localhost:3000"

echo
echo "  Base PostgreSQL : ${DB_HOST}:${DB_PORT} (utilisateur ${DB_USER})"
echo "  Passerelle      : http://localhost:${GATEWAY_PORT}  (redirige vers le frontend)"
echo "  Logs            : .run/logs/*.log"
echo "  Arrêt           : bash scripts/stop-local.sh"
echo
exit $status
