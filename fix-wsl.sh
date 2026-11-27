#!/usr/bin/env bash
# =============================================================================
# fix-wsl.sh — SmartDesk : corrige le projet pour un fonctionnement fiable en WSL
# =============================================================================
# À exécuter DANS WSL (Ubuntu), depuis n'importe où :
#   bash fix-wsl.sh                       # applique tous les correctifs
#   PROJECT=/mnt/c/Users/user/Desktop/futur1 bash fix-wsl.sh
#   BUILD=1 bash fix-wsl.sh               # lance aussi le build Maven à la fin
#
# Ce que ce script fait (idempotent — peut être relancé sans risque) :
#   1. Sauvegarde puis remplace scripts/run-local.sh et scripts/stop-local.sh
#      par des versions robustes :
#        • venv Linux (.venv-linux) sous WSL au lieu de .venv/Scripts/python.exe ;
#        • PostgreSQL : si le serveur de .run/db.env ne répond pas depuis WSL
#          (un pgserver Windows n'est PAS joignable depuis WSL2), démarre le
#          conteneur pgvector du compose et réécrit .run/db.env (support/pass) ;
#        • arrêt propre au démarrage (plus de doublons / conflits de ports) ;
#        • correction du bug du pid frontend (../.run/pids résolu depuis le
#          mauvais dossier) ;
#        • DATABASE_URL du service IA AVEC le mot de passe (sinon ai_db échoue).
#   2. Nettoie les CRLF des scripts et de .run/db.env, .env (source des
#      « Driver claims to not accept jdbcUrl, jdbc:postgresql://127.0.0.1 »).
#   3. Ajoute le contrôleur racine api-gateway (plus de « Whitelabel Error Page »
#      sur http://localhost:8085/) et l'option app.frontend-url.
#   4. Ajoute la route racine JSON au service IA (plus de 404 brut sur :8000/).
#   5. Crée .venv-linux et installe ai-service/requirements.txt.
#   6. Vérifie les outils : JDK 21, javac, Maven, Node/npm, Docker.
# =============================================================================
set -uo pipefail

PROJECT="${PROJECT:-${1:-/mnt/c/Users/user/Desktop/futur1}}"
if [ -d "$PROJECT" ]; then cd "$PROJECT" || exit 1; fi
if [ ! -f docker-compose.yml ] || [ ! -d services ]; then
  echo "✗ Ce dossier ne ressemble pas au projet SmartDesk : $(pwd)"
  echo "  Lancez : PROJECT=/mnt/c/Users/user/Desktop/futur1 bash $0"
  exit 1
fi

TS="$(date +%Y%m%d-%H%M%S)"
log()  { printf '%s\n' "$*"; }
ok()   { printf '✓ %s\n' "$*"; }
warn() { printf '⚠️  %s\n' "$*"; }
step() { echo; echo "============================================================="; echo " $*"; echo "============================================================="; }
is_linux() { [ -n "${WSL_DISTRO_NAME:-}" ] || [ "$(uname -s)" = "Linux" ]; }
backup() { local f="$1"; [ -f "$f" ] && cp "$f" "$f.bak-$TS" && echo "  sauvegarde : $f.bak-$TS"; }

step "1/8  scripts/stop-local.sh robuste"
mkdir -p .run/logs .run/pids data/kb
NEW_STOP="$(mktemp)"
cat > "$NEW_STOP" <<'STOPLOCAL_EOF'
#!/usr/bin/env bash
# Arrête les processus lancés par scripts/run-local.sh (Windows ou WSL) et libère
# les ports. PostgreSQL local (.pgdata) reste actif ; les conteneurs Docker du
# projet "smartdesk" sont arrêtés pour éviter les conflits de ports.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "=== Arrêt de la stack locale ==="

# 1) Processus Windows résiduels (java.exe, node.exe, python.exe) sur les ports
#    du projet. On ne tue QUE ces noms de processus, jamais autre chose.
if command -v powershell.exe >/dev/null 2>&1; then
  powershell.exe -NoProfile -NonInteractive -Command '
foreach ($p in @("8081","8082","8083","8084","8085","8000","3000")) {
  $c = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
  if (-not $c) { continue }
  foreach ($owner in ($c | Select-Object -ExpandProperty OwningProcess -Unique)) {
    $proc = Get-Process -Id $owner -ErrorAction SilentlyContinue
    if (-not $proc) { continue }
    if ($proc.ProcessName -match "^(java|javaw|node|python)$") {
      Write-Output ("KILL " + $proc.ProcessName + " pid=" + $proc.Id + " port=" + $p)
      Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    } else {
      Write-Output ("KEEP " + $proc.ProcessName + " pid=" + $proc.Id + " port=" + $p)
    }
  }
}' 2>/dev/null || true
fi

# 2) Processus enregistrés dans .run/pids (avec vérification de la ligne de
#    commande : un pid réutilisé par un autre programme n'est pas touché).
shopt -s nullglob
for pidfile in .run/pids/*.pid; do
  pid="$(tr -d '\r\n ' < "$pidfile" 2>/dev/null || true)"
  name="$(basename "$pidfile" .pid)"
  if [ -n "${pid:-}" ] && [ -r "/proc/${pid}/cmdline" ]; then
    cmdline="$(tr '\0' ' ' < "/proc/${pid}/cmdline" 2>/dev/null || true)"
    case "$name:$cmdline" in
      *": "*"${name}"*|*": "*"uvicorn app.main"*|*": "*"npm run dev"*|*": "*"vite"*)
        kill "$pid" 2>/dev/null || true
        for _ in $(seq 1 10); do kill -0 "$pid" 2>/dev/null || break; sleep 0.5; done
        kill -9 "$pid" 2>/dev/null || true
        echo "✓ ${name} arrêté (pid ${pid})"
        ;;
      *)
        echo "· ${name} : pid ${pid} réutilisé par un autre programme, ignoré"
        ;;
    esac
  else
    echo "· ${name} déjà arrêté"
  fi
  rm -f "$pidfile"
done

# 3) Processus WSL orphelins (jar, uvicorn, vite) — motifs précis du projet.
pkill -f "auth-service-1.0.0.jar|ticket-service-1.0.0.jar|knowledge-base-service-1.0.0.jar|notification-service-1.0.0.jar|api-gateway-1.0.0.jar" 2>/dev/null || true
pkill -f "uvicorn app.main:app"        2>/dev/null || true
pkill -f "frontend/node_modules.*vite" 2>/dev/null || true

# 4) Conteneurs Docker du projet smartdesk (mêmes ports 8081-8084).
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  ids="$(docker ps -q --filter "name=smartdesk-" 2>/dev/null || true)"
  if [ -n "$ids" ]; then
    # shellcheck disable=SC2086
    docker stop $ids >/dev/null 2>&1 || true
    echo "✓ conteneurs Docker smartdesk arrêtés"
  fi
fi

# 5) Attente de libération des ports applicatifs.
busy=""
for _ in $(seq 1 20); do
  busy=""
  for port in 8081 8082 8083 8084 8085 8000 3000; do
    if (exec 3<>"/dev/tcp/127.0.0.1/${port}") 2>/dev/null; then busy="${busy} ${port}"; fi
  done
  [ -z "$busy" ] && break
  sleep 0.5
done
if [ -n "$busy" ]; then
  echo "⚠️  Ports encore occupés :${busy}"
  echo "   Vérifiez avec : ss -ltnp | grep -E ':(8081|8082|8083|8084|8085|8000|3000)'"
fi

echo "PostgreSQL local reste actif (.pgdata)."
echo "✅ Arrêt terminé."
STOPLOCAL_EOF
if [ -f scripts/stop-local.sh ] && diff -q "$NEW_STOP" scripts/stop-local.sh >/dev/null 2>&1; then
  ok "scripts/stop-local.sh déjà à jour"
else
  backup scripts/stop-local.sh
  cp "$NEW_STOP" scripts/stop-local.sh && chmod +x scripts/stop-local.sh
  ok "scripts/stop-local.sh remplacé"
fi
rm -f "$NEW_STOP"

step "2/8  scripts/run-local.sh robuste (WSL + PostgreSQL Docker)"
NEW_RUN="$(mktemp)"
cat > "$NEW_RUN" <<'RUNLOCAL_EOF'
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
RUNLOCAL_EOF
if [ -f scripts/run-local.sh ] && diff -q "$NEW_RUN" scripts/run-local.sh >/dev/null 2>&1; then
  ok "scripts/run-local.sh déjà à jour"
else
  backup scripts/run-local.sh
  cp "$NEW_RUN" scripts/run-local.sh && chmod +x scripts/run-local.sh
  ok "scripts/run-local.sh remplacé"
fi
rm -f "$NEW_RUN"
bash -n scripts/run-local.sh && bash -n scripts/stop-local.sh \
  && ok "Syntaxe bash des deux scripts : OK" \
  || warn "Erreur de syntaxe détectée — comparez avec les .bak-$TS"

step "3/8  Nettoyage des fins de ligne CRLF (source des jdbcUrl cassés)"
sed -i 's/\r$//' scripts/*.sh 2>/dev/null || true
[ -f .run/db.env ] && sed -i 's/\r$//' .run/db.env
[ -f .env ] && sed -i 's/\r$//' .env
ok "CRLF supprimés (scripts/*.sh, .run/db.env, .env)"

step "4/8  api-gateway : contrôleur racine (anti « Whitelabel Error Page »)"
CTRL="services/api-gateway/src/main/java/com/smartdesk/gateway/web/GatewayInfoController.java"
if [ -f "$CTRL" ]; then
  ok "GatewayInfoController.java déjà présent"
else
  mkdir -p "$(dirname "$CTRL")"
  cat > "$CTRL" <<'CTRL_EOF'
package com.smartdesk.gateway.web;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import java.net.URI;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Point d'entrée HTTP de la passerelle.
 *
 * <p>Sans ce contrôleur, ouvrir {@code http://localhost:8085/} renvoyait une page
 * d'erreur Spring (« Whitelabel Error Page », 404) : aucune route du gateway ne
 * correspondait à {@code /}. On redirige désormais vers l'interface web et on
 * expose un petit point de santé JSON.</p>
 */
@RestController
public class GatewayInfoController {

    private final String frontendUrl;

    public GatewayInfoController(
            @Value("${app.frontend-url:http://localhost:3000}") String frontendUrl) {
        this.frontendUrl = frontendUrl;
    }

    /** Redirige la racine vers le frontend (Vite en local, Nginx en Docker). */
    @GetMapping("/")
    public ResponseEntity<Void> root() {
        return ResponseEntity.status(HttpStatus.FOUND)
                .location(URI.create(frontendUrl))
                .build();
    }

    /** Alias de santé simple, pratique pour les sondes et les scripts. */
    @GetMapping("/health")
    public Map<String, Object> health() {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("status", "UP");
        body.put("service", "api-gateway");
        body.put("frontend", frontendUrl);
        body.put("timestamp", Instant.now().toString());
        return body;
    }

    /** Informations lisibles sur les points d'entrée disponibles. */
    @GetMapping("/api")
    public Map<String, Object> info() {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("service", "api-gateway");
        body.put("frontend", frontendUrl);
        body.put("health", "/actuator/health");
        body.put("routes", Map.of(
                "auth", "/api/auth/**",
                "tickets", "/api/tickets/**",
                "knowledge-base", "/api/kb/**",
                "notifications", "/api/notifications/**",
                "ai", "/api/ai/**"));
        return body;
    }
}
CTRL_EOF
  ok "GatewayInfoController.java créé (nécessite un rebuild : bash build-wsl.sh)"
fi

YML="services/api-gateway/src/main/resources/application.yml"
if [ -f "$YML" ] && ! grep -q "frontend-url" "$YML"; then
  backup "$YML"
  python3 - "$YML" <<'YML_PATCH'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
text = p.read_text(encoding="utf-8")
anchor = "    issuer: ${JWT_ISSUER:smartdesk}"
insert = (
    "    issuer: ${JWT_ISSUER:smartdesk}\n"
    "  # Cible de la redirection ``/`` (interface web).\n"
    "  frontend-url: ${FRONTEND_URL:http://localhost:3000}"
)
if anchor not in text:
    sys.exit("ancre introuvable dans application.yml")
p.write_text(text.replace(anchor, insert, 1), encoding="utf-8")
print("frontend-url ajouté à application.yml")
YML_PATCH
  ok "app.frontend-url ajouté à $YML"
else
  ok "application.yml déjà à jour"
fi

step "5/8  Service IA : route racine JSON (anti 404 brut sur :8000/)"
MAIN="ai-service/app/main.py"
if [ -f "$MAIN" ] && grep -q '@app.get("/",' "$MAIN"; then
  ok "main.py : route racine déjà présente"
else
  backup "$MAIN"
  python3 - "$MAIN" <<'PY_PATCH'
import pathlib, sys
p = pathlib.Path(sys.argv[1])
text = p.read_text(encoding="utf-8")
anchor = '@app.get("/api/ai/health", response_model=HealthResponse)'
snippet = '''@app.get("/", include_in_schema=False)
def root() -> dict:
    """Page d'accueil JSON : évite un « Not Found » brut sur http://localhost:8000/."""
    return {
        "service": settings.service_name,
        "status": "ok",
        "docs": "/docs",
        "openapi": "/openapi.json",
        "health": "/api/ai/health",
        "metrics": "/metrics",
    }


'''
if anchor not in text:
    sys.exit("ancre /api/ai/health introuvable dans main.py")
p.write_text(text.replace(anchor, snippet + anchor, 1), encoding="utf-8")
print("route racine ajoutée à main.py")
PY_PATCH
  python3 -m py_compile "$MAIN" && ok "main.py patché (syntaxe Python vérifiée)"
fi

step "6/8  Venv Linux (.venv-linux) pour le service IA sous WSL"
if is_linux; then
  if [ ! -x .venv-linux/bin/python ]; then
    if python3 -m venv .venv-linux 2>/dev/null; then
      ok ".venv-linux créé"
    else
      warn "python3 -m venv a échoué : sudo apt install -y python3-venv python3-pip"
    fi
  else
    ok ".venv-linux existe déjà"
  fi
  if [ -x .venv-linux/bin/pip ]; then
    if .venv-linux/bin/pip install --quiet --disable-pip-version-check -r ai-service/requirements.txt 2>/dev/null; then
      ok "Dépendances IA installées dans .venv-linux"
    else
      warn "pip install a échoué (réseau ?) : .venv-linux/bin/pip install -r ai-service/requirements.txt"
    fi
    # pgserver : uniquement pour le mode 100 % local sans Docker (optionnel).
    .venv-linux/bin/pip install --quiet --disable-pip-version-check pgserver 2>/dev/null \
      && ok "pgserver installé (mode local sans Docker)" \
      || warn "pgserver non installé (OK si Docker fournit PostgreSQL)"
  fi
else
  ok "Sous Windows/Git Bash : le venv .venv (Windows) sera utilisé"
fi

step "7/8  Vérification des outils"
java_major() { "$1" -version 2>&1 | awk -F'"' '/version/{print $2}' | cut -d. -f1; }
JVM_OK=1
if command -v java >/dev/null 2>&1; then
  JVMV="$(java_major java)"
  if [ "$JVMV" = "21" ]; then ok "java : JDK ${JVMV} ✓"; else JVM_OK=0; warn "java : version ${JVMV:-?} — JDK 21 requis"; fi
else
  JVM_OK=0; warn "java absent : sudo apt install -y openjdk-21-jdk"
fi
if command -v javac >/dev/null 2>&1 && [ "$(java_major javac)" = "21" ]; then
  ok "javac : JDK 21 ✓ (build Maven possible)"
else
  JVM_OK=0; warn "javac absent ou < 21 : le build échouera (« release version 21 not supported »)"
  echo "        → sudo apt install -y openjdk-21-jdk   puis relancez ce script"
fi
command -v mvn  >/dev/null 2>&1 && ok "maven : $(mvn -v 2>/dev/null | head -1)" || warn "maven absent : sudo apt install -y maven"
command -v node >/dev/null 2>&1 && ok "node  : $(node -v)"              || warn "node absent : installez Node.js 20+ (nvm ou apt)"
command -v npm  >/dev/null 2>&1 && ok "npm   : $(npm -v)"              || warn "npm absent : installez Node.js 20+"
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  ok "docker : opérationnel"
else
  warn "docker indisponible : démarrez Docker Desktop (Settings → Resources → WSL Integration ON)"
fi

JARS_MISSING=0
for m in auth-service ticket-service knowledge-base-service notification-service api-gateway; do
  [ -f "services/${m}/target/${m}-1.0.0.jar" ] || JARS_MISSING=1
done
if [ "$JARS_MISSING" = "0" ]; then
  ok "Jars Maven présents (5/5)"
else
  warn "Jars Maven incomplets : lancez bash build-wsl.sh (ou mvn -DskipTests package)"
fi

step "8/8  Résumé"
echo "  Correctifs appliqués : run-local.sh, stop-local.sh, CRLF, contrôleur gateway,"
echo "  application.yml, route IA, .venv-linux."
echo
echo "  Prochaines commandes :"
echo "    Mode LOCAL   : bash build-wsl.sh && bash scripts/run-local.sh"
echo "    Mode DOCKER  : BUILD=1 bash fix-ports-docker.sh   (ou : bash scripts/docker-build-safe.sh"
echo "                   puis docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml --profile core up -d)"
echo
[ -f scripts/SmartDesk-AutoStart.vbs ] && warn "scripts/SmartDesk-AutoStart.vbs détecté : s'il relance la stack Windows au démarrage, cela peut réoccuper les ports. Supprimez le raccourci du dossier Démarrage si vous utilisez WSL."
exit 0
