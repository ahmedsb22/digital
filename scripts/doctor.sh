#!/usr/bin/env bash
# ============================================================
# SmartDesk Doctor — diagnostic + réparation + vérification
# Usage : bash scripts/doctor.sh [all|start|stop|status|verify]
#         FORCE_BUILD=1 bash scripts/doctor.sh   (recompile Maven)
# Ne pousse jamais rien sur Git, ne supprime aucune donnée.
# ============================================================
set +H
set -uo pipefail

# ---------- Couleurs ----------
if [ -t 1 ]; then
  G=$'\033[0;32m'; R=$'\033[0;31m'; Y=$'\033[1;33m'; B=$'\033[0;36m'; D=$'\033[2m'; N=$'\033[0m'
else
  G=""; R=""; Y=""; B=""; D=""; N=""
fi
ok()   { printf '%s\n' "${G}  [OK]${N} $*"; }
warn() { printf '%s\n' "${Y}  [!!]${N} $*"; }
err()  { printf '%s\n' "${R}  [KO]${N} $*"; }
step() { printf '\n%s\n' "${B}==> $*${N}"; }
note() { printf '%s\n' "${D}      $*${N}"; }

ACTION="${1:-all}"
GATEWAY_PORT="${GATEWAY_PORT:-8085}"
GW="http://127.0.0.1:${GATEWAY_PORT}"
JAVA_OPTS="${JAVA_OPTS:--Xms64m -Xmx384m -Xss512k -XX:MaxMetaspaceSize=256m -XX:+UseSerialGC}"
FAIL=0

# ---------- Racine du projet ----------
ROOT=""; d="$PWD"
while [ "$d" != "/" ]; do
  if [ -f "$d/pom.xml" ] && [ -d "$d/ai-service" ]; then ROOT="$d"; break; fi
  d="$(dirname "$d")"
done
if [ -z "$ROOT" ]; then
  for c in /mnt/c/Users/user/Desktop/futur1 "$HOME/futur1"; do
    [ -f "$c/pom.xml" ] && { ROOT="$c"; break; }
  done
fi
[ -n "$ROOT" ] || { err "Projet SmartDesk introuvable (pom.xml + ai-service)."; exit 1; }
cd "$ROOT" || exit 1
mkdir -p .run/logs .run/pids data/kb

# ---------- Python ----------
if   [ -x "$ROOT/.venv/Scripts/python.exe" ]; then PY="$ROOT/.venv/Scripts/python.exe"
elif [ -x "$ROOT/.venv/bin/python" ];          then PY="$ROOT/.venv/bin/python"
else PY="python3"; fi

# ---------- taskkill (PID Windows) ----------
TK=""
command -v taskkill.exe >/dev/null 2>&1 && TK="taskkill.exe"
[ -z "$TK" ] && [ -x /mnt/c/Windows/System32/taskkill.exe ] && TK="/mnt/c/Windows/System32/taskkill.exe"

# ---------- Helpers ----------
code()      { curl -s -o /dev/null -w '%{http_code}' -m "${2:-5}" "$1" 2>/dev/null || printf '000'; }
alive()     { [ "$(code "$1" "${2:-5}")" = "200" ]; }
port_busy() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

json_get() {
  printf '%s' "$1" | "$PY" -c '
import sys, json
try: d = json.load(sys.stdin)
except Exception: print(""); raise SystemExit
v = d
for p in sys.argv[1].split("."):
    v = v.get(p) if isinstance(v, dict) else None
print("" if v is None else v)' "$2" 2>/dev/null
}

db_read() {
  DB_HOST=""; DB_PORT=""; DB_USER=""; DB_PASSWORD=""
  [ -f .run/db.env ] || return 0
  local line
  while IFS= read -r line; do
    line="${line%$'\r'}"
    case "$line" in
      "export DB_HOST="*)     DB_HOST="${line#export DB_HOST=}" ;;
      "export DB_PORT="*)     DB_PORT="${line#export DB_PORT=}" ;;
      "export DB_USER="*)     DB_USER="${line#export DB_USER=}" ;;
      "export DB_PASSWORD="*) DB_PASSWORD="${line#export DB_PASSWORD=}" ;;
    esac
  done < .run/db.env
}

pid_matches() {
  [ -r "/proc/$1/cmdline" ] || return 1
  tr '\0' ' ' < "/proc/$1/cmdline" 2>/dev/null | grep -q "$2"
}

# ---------- Chargement des variables LLM depuis .env ----------
load_env_llm() {
  [ -f .env ] || return 0
  local line key val
  while IFS= read -r line; do
    line="${line%$'\r'}"
    case "$line" in ''|'#'*) continue ;; esac
    key="${line%%=*}"; val="${line#*=}"
    case "$key" in
      LLM_PROVIDER|LLM_API_BASE|LLM_API_MODEL|LLM_API_KEY|LLM_API_TIMEOUT_SECONDS|\
GROQ_API_KEY|GROQ_API_BASE|GROQ_MODEL|\
LLM_MODEL|AGENT_MODEL|REWRITE_MODEL|RERANK_MODEL|EMBED_MODEL|EMBED_DIM)
        export "$key=$val" ;;
    esac
  done < .env
}

# ---------- 1. Prérequis ----------
check_prereq() {
  step "1/8  Prérequis"
  if command -v java >/dev/null 2>&1; then ok "java $(java -version 2>&1 | head -1)"; else err "Java absent (JDK 21 requis)"; FAIL=1; fi
  command -v mvn  >/dev/null 2>&1 && ok "maven $(mvn -v 2>/dev/null | head -1 | awk '{print $3}')" || warn "Maven absent : recompilation impossible"
  command -v node >/dev/null 2>&1 && ok "node $(node -v)"  || warn "Node absent : frontend non démarré"
  command -v curl >/dev/null 2>&1 && ok "curl présent"     || { err "curl absent"; FAIL=1; }
  [ -x "$PY" ] && ok "python : $PY" || { err "Python introuvable"; FAIL=1; }
  command -v docker >/dev/null 2>&1 && ok "docker présent" || note "Docker absent → mode local natif (normal sur ce poste)"
}

# ---------- 2. Ollama : choisir le bon démon ----------
detect_ollama() {
  step "2/8  Ollama"
  OLLAMA_BASE=""; GEN_MODEL=""
  local u tags
  for u in "${OLLAMA_URL:-}" "http://localhost:11434" "http://127.0.0.1:11434" "http://[::1]:11434"; do
    [ -n "$u" ] || continue
    tags="$(curl -s -m 4 "$u/api/tags" 2>/dev/null)"
    if printf '%s' "$tags" | grep -q 'mxbai-embed-large'; then OLLAMA_BASE="$u"; break; fi
  done
  if [ -z "$OLLAMA_BASE" ]; then
    warn "Aucun démon Ollama exposant mxbai-embed-large → embeddings en repli hash:1024"
    return 0
  fi
  ok "Démon retenu : $OLLAMA_BASE"
  tags="$(curl -s -m 4 "$OLLAMA_BASE/api/tags" 2>/dev/null)"
  local m
  for m in qwen2.5-coder:1.5b qwen2.5:1.5b-instruct qwen3:4b qwen:latest; do
    if printf '%s' "$tags" | grep -q "$m"; then GEN_MODEL="$m"; break; fi
  done
  [ -n "$GEN_MODEL" ] && ok "Modèle de génération local : $GEN_MODEL" || warn "Aucun modèle de génération local"
}

# ---------- 3. PostgreSQL ----------
start_db() {
  step "3/8  PostgreSQL local"
  db_read
  if [ -n "$DB_PORT" ] && port_busy "$DB_PORT"; then
    ok "Déjà actif sur ${DB_HOST}:${DB_PORT}"; return 0
  fi
  note "Démarrage via scripts/dev_db.py"
  "$PY" scripts/dev_db.py > .run/logs/db.log 2>&1 || true
  db_read
  local i
  for i in $(seq 1 45); do
    if [ -n "$DB_PORT" ] && port_busy "$DB_PORT"; then
      ok "Prêt sur ${DB_HOST}:${DB_PORT} (utilisateur ${DB_USER})"; return 0
    fi
    sleep 1
  done
  err "PostgreSQL injoignable — .run/logs/db.log"
  tail -6 .run/logs/db.log 2>/dev/null | sed 's/^/      /'
  FAIL=1; return 1
}

# ---------- 4. Build ----------
build_backend() {
  step "4/8  Build backend"
  local need=0 s
  for s in auth-service ticket-service knowledge-base-service notification-service api-gateway; do
    [ -f "services/$s/target/$s-1.0.0.jar" ] || need=1
  done
  if [ "$need" = 0 ] && [ "${FORCE_BUILD:-0}" != "1" ]; then
    ok "Jars présents (FORCE_BUILD=1 pour recompiler)"; return 0
  fi
  command -v mvn >/dev/null 2>&1 || { err "Maven absent : impossible de compiler"; FAIL=1; return 1; }
  note "mvn -DskipTests package (1 à 3 min)"
  if mvn -q -B -DskipTests package > .run/logs/maven.log 2>&1; then
    ok "BUILD SUCCESS"
  else
    err "Échec du build — extraits :"
    grep -E '^\[ERROR\]' .run/logs/maven.log 2>/dev/null | head -12 | sed 's/^/      /'
    FAIL=1; return 1
  fi
}

build_frontend() {
  [ -d frontend ] || return 0
  if [ ! -d frontend/node_modules ]; then
    note "npm install (frontend)"
    (cd frontend && npm install --no-audit --no-fund > "$ROOT/.run/logs/npm.log" 2>&1) \
      && ok "Dépendances frontend installées" || warn "npm install en échec (.run/logs/npm.log)"
  fi
}

# ---------- 5. Arrêt propre ----------
stop_stack() {
  step "Arrêt de la stack"
  [ -f scripts/stop-local.sh ] && bash scripts/stop-local.sh >/dev/null 2>&1 || true
  local f pid pat name
  for f in .run/pids/*.pid; do
    [ -e "$f" ] || continue
    name="$(basename "$f" .pid)"
    pid="$(tr -dc '0-9' < "$f" 2>/dev/null || true)"
    if [ -n "$pid" ]; then
      case "$name" in
        ai-service) pat='uvicorn' ;;
        frontend)   pat='vite|npm' ;;
        *)          pat="$name" ;;
      esac
      if pid_matches "$pid" "$pat"; then kill "$pid" 2>/dev/null || true
      elif [ -n "$TK" ]; then "$TK" //F //PID "$pid" >/dev/null 2>&1 || true; fi
    fi
    rm -f "$f"
  done
  for pat in 'auth-service-1.0.0.jar' 'ticket-service-1.0.0.jar' 'knowledge-base-service-1.0.0.jar' \
             'notification-service-1.0.0.jar' 'api-gateway-1.0.0.jar' 'uvicorn app.main:app' 'vite --host'; do
    pkill -f "$pat" 2>/dev/null || true
  done
  sleep 2
  ok "Processus arrêtés (PostgreSQL local conservé)"
}

# ---------- 6. Démarrage ----------
wait_http() {
  local name="$1" url="$2" log="$3" tries="${4:-70}" i
  for i in $(seq 1 "$tries"); do
    alive "$url" 4 && { ok "$name prêt"; return 0; }
    sleep 2
  done
  err "$name n'a pas démarré"
  [ -f "$log" ] && tail -40 "$log" 2>/dev/null | grep -Ev '^[[:space:]]+at ' | tail -12 | sed 's/^/      /'
  FAIL=1; return 1
}

start_java() {
  local name="$1" port="$2" jar="$3" db="$4"
  [ -f "$jar" ] || { err "$name : jar manquant ($jar)"; FAIL=1; return 1; }
  alive "http://127.0.0.1:${port}/actuator/health" 4 && { ok "$name déjà actif (:$port)"; return 0; }
  if port_busy "$port"; then
    warn "$name : port $port occupé par un processus inconnu — nettoyage"
    pkill -f "$(basename "$jar")" 2>/dev/null || true
    [ -n "$TK" ] && "$TK" //F //IM java.exe >/dev/null 2>&1 || true
    sleep 4
  fi
  (
    export SERVER_PORT="$port"
    export SPRING_DATASOURCE_URL="jdbc:postgresql://${DB_HOST}:${DB_PORT}/${db}"
    export SPRING_DATASOURCE_USERNAME="${DB_USER}"
    export SPRING_DATASOURCE_PASSWORD="${DB_PASSWORD}"
    export JWT_SECRET JWT_ISSUER INTERNAL_TOKEN
    export AI_SERVICE_URL="http://127.0.0.1:8000"
    export NOTIFICATION_SERVICE_URL="http://127.0.0.1:8084"
    export KB_STORAGE_DIR="$ROOT/data/kb"
    export APP_SEED_ENABLED=true APP_KB_SEED_ENABLED=true
    export CACHE_TYPE=simple REDIS_HEALTH_ENABLED=false MANAGEMENT_HEALTH_REDIS_ENABLED=false
    nohup java $JAVA_OPTS -Duser.timezone=GMT -jar "$jar" > ".run/logs/${name}.log" 2>&1 &
    echo $! > ".run/pids/${name}.pid"
  )
  note "$name → :$port"
}

start_ai() {
  alive "http://127.0.0.1:8000/api/ai/health" 6 && { ok "ai-service déjà actif (:8000)"; return 0; }
  if port_busy 8000; then
    warn "Port 8000 occupé — arrêt de l'orphelin"
    pkill -f 'uvicorn app.main:app' 2>/dev/null || true; sleep 3
  fi
  (
    export DATABASE_URL="postgresql://${DB_USER}:${DB_PASSWORD}@${DB_HOST}:${DB_PORT}/ai_db"
    [ -n "$OLLAMA_BASE" ] && export OLLAMA_URL="$OLLAMA_BASE"
    [ -n "$GEN_MODEL" ]   && export LLM_MODEL="$GEN_MODEL" && export AGENT_MODEL="$GEN_MODEL"
    export PYTHONUTF8=1 PYTHONUNBUFFERED=1
    export PASSWORD_RESET_EXPOSE_TOKEN="${PASSWORD_RESET_EXPOSE_TOKEN:-true}"
    nohup "$PY" -m uvicorn --app-dir "$ROOT/ai-service" app.main:app \
      --host 127.0.0.1 --port 8000 > "$ROOT/.run/logs/ai-service.log" 2>&1 &
    echo $! > "$ROOT/.run/pids/ai-service.pid"
  )
  note "ai-service → :8000"
}

start_frontend() {
  alive "http://127.0.0.1:3000/" 3 && { ok "frontend déjà actif (:3000)"; return 0; }
  [ -d frontend ] || { warn "Dossier frontend absent"; return 0; }
  [ -d frontend/node_modules ] || { warn "frontend/node_modules absent"; return 1; }
  (
    cd "$ROOT/frontend" || exit 1
    export VITE_API_PROXY="http://127.0.0.1:${GATEWAY_PORT}"
    nohup npm run dev > "$ROOT/.run/logs/frontend.log" 2>&1 &
    echo $! > "$ROOT/.run/pids/frontend.pid"
  )
  note "frontend → :3000"
}

start_stack() {
  step "6/8  Démarrage des services"
  export JWT_SECRET="${JWT_SECRET:-dev-secret-key-change-me-in-production-0123456789abcdef}"
  export JWT_ISSUER="${JWT_ISSUER:-smartdesk}"
  export INTERNAL_TOKEN="${INTERNAL_TOKEN:-internal-dev-token}"
  load_env_llm

  start_java auth-service            8081 services/auth-service/target/auth-service-1.0.0.jar                       auth_db
  start_java ticket-service          8082 services/ticket-service/target/ticket-service-1.0.0.jar                   ticket_db
  start_java notification-service    8084 services/notification-service/target/notification-service-1.0.0.jar       notification_db
  start_java knowledge-base-service  8083 services/knowledge-base-service/target/knowledge-base-service-1.0.0.jar   kb_db
  start_ai
  wait_http auth-service            "http://127.0.0.1:8081/actuator/health" .run/logs/auth-service.log
  wait_http ticket-service          "http://127.0.0.1:8082/actuator/health" .run/logs/ticket-service.log
  wait_http notification-service    "http://127.0.0.1:8084/actuator/health" .run/logs/notification-service.log
  wait_http knowledge-base-service  "http://127.0.0.1:8083/actuator/health" .run/logs/knowledge-base-service.log
  wait_http ai-service              "http://127.0.0.1:8000/api/ai/health"   .run/logs/ai-service.log 90

  start_java api-gateway "$GATEWAY_PORT" services/api-gateway/target/api-gateway-1.0.0.jar auth_db
  wait_http api-gateway             "http://127.0.0.1:${GATEWAY_PORT}/actuator/health" .run/logs/api-gateway.log
  start_frontend
  wait_http frontend                "http://127.0.0.1:3000/" .run/logs/frontend.log 40
}

# ---------- 7. Vérification fonctionnelle ----------
verify_api() {
  step "7/8  Vérification fonctionnelle (via le gateway)"
  local out token uid base
  base="$(curl -s -m 20 -X POST "$GW/api/auth/login" -H 'Content-Type: application/json' \
          -d '{"email":"admin@smartdesk.io","password":"Admin@12345"}')"
  token="$(json_get "$base" token)"
  if [ -z "$token" ]; then err "Login admin échoué : $(printf '%s' "$base" | head -c 160)"; FAIL=1; return 1; fi
  uid="$(json_get "$base" user.id)"
  ok "Login admin (JWT ${#token} caractères)"
  H=(-H "Authorization: Bearer $token")

  chk() { # chk libellé attendu code
    if [ "$3" = "$2" ]; then ok "$1 → $3"; else err "$1 → $3 (attendu $2)"; FAIL=1; fi
  }
  chk "GET  /api/auth/me"           200 "$(code "$GW/api/auth/me" 10)"  ; 
  out="$(curl -s -m 15 -X PATCH "$GW/api/auth/me" "${H[@]}" -H 'Content-Type: application/json' \
         -d '{"fullName":"Amine Cherif","department":"Direction SI"}' -o /dev/null -w '%{http_code}')"
  chk "PATCH /api/auth/me"          200 "$out"
  chk "GET  /api/notifications"     200 "$(code "$GW/api/notifications" 10)"
  chk "GET  /api/tickets"           200 "$(code "$GW/api/tickets" 10)"
  chk "GET  /api/tickets/stats"     200 "$(code "$GW/api/tickets/stats" 10)"
  chk "GET  /api/kb/stats"          200 "$(code "$GW/api/kb/stats" 10)"
  chk "GET  /api/ai/health"         200 "$(code "$GW/api/ai/health" 15)"
  chk "401 sans jeton"              401 "$(code "$GW/api/tickets" 10)"

  # Ticket + pièces jointes
  local tk tid
  tk="$(curl -s -m 30 -X POST "$GW/api/tickets" "${H[@]}" -H 'Content-Type: application/json' \
        -d '{"title":"[doctor] Vérification","description":"Test automatisé","priority":"LOW","category":"NETWORK"}')"
  tid="$(json_get "$tk" id)"
  [ -n "$tid" ] && ok "Création ticket ($(json_get "$tk" reference))" || { err "Création ticket : $(printf '%s' "$tk" | head -c 160)"; FAIL=1; }

  if [ -n "$tid" ]; then
    local pj="$(mktemp /tmp/sdpj-XXXXXX.md)"
    printf 'Pièce jointe de test doctor\n' > "$pj"
    local up aid
    up="$(curl -s -m 40 -X POST "$GW/api/tickets/$tid/attachments" "${H[@]}" -F "file=@$pj;type=text/markdown")"
    aid="$(json_get "$up" id)"
    [ -n "$aid" ] && ok "Upload pièce jointe" || { err "Upload pièce jointe : $(printf '%s' "$up" | head -c 160)"; FAIL=1; }
    if [ -n "$aid" ]; then
      local dl="$(mktemp /tmp/sddl-XXXXXX.md)"
      curl -s -m 30 "$GW/api/tickets/$tid/attachments/$aid" "${H[@]}" -o "$dl"
      if cmp -s "$pj" "$dl"; then ok "Téléchargement identique à l'original"; else err "Contenu téléchargé différent"; FAIL=1; fi
      chk "DELETE pièce jointe" 204 "$(curl -s -m 20 -o /dev/null -w '%{http_code}' -X DELETE "$GW/api/tickets/$tid/attachments/$aid" "${H[@]}")"
      rm -f "$dl"
    fi
    rm -f "$pj"
  fi

  # RAG : recherche + chat + feedback
  local sr ch rid
  sr="$(curl -s -m 90 -X POST "$GW/api/ai/search" "${H[@]}" -H 'Content-Type: application/json' \
        -d '{"query":"Comment me connecter au VPN ?","top_k":5,"strategy":"baseline"}')"
  [ -n "$(json_get "$sr" hits)" ] && ok "Recherche sémantique (des hits retournés)" || warn "Recherche sémantique sans hit (corpus vide ?)"
  note "Chat RAG en cours (peut prendre 30-90 s selon le fournisseur)…"
  ch="$(curl -s -m 240 -X POST "$GW/api/ai/chat" "${H[@]}" -H 'Content-Type: application/json' \
        -d '{"message":"Comment me connecter au VPN ?","user_id":"'"$uid"'","strategy":"baseline"}')"
  rid="$(json_get "$ch" request_id)"
  if [ -n "$(json_get "$ch" answer)" ]; then
    ok "Chat RAG répondu (request_id=${rid:-none})"
  else
    err "Chat RAG sans réponse : $(printf '%s' "$ch" | head -c 200)"; FAIL=1
  fi
  if [ -n "$rid" ]; then
    chk "POST /api/ai/feedback" 201 "$(curl -s -m 20 -o /dev/null -w '%{http_code}' -X POST "$GW/api/ai/feedback" \
        -H 'Content-Type: application/json' \
        -d '{"request_id":"'"$rid"'","rating":1,"user_id":"'"$uid"'"}')"
  fi

  # Reset de mot de passe (compte jetable)
  local mail reset tok2
  mail="doctor.$(date +%s)@smartdesk.io"
  curl -s -m 20 -o /dev/null -X POST "$GW/api/auth/register" -H 'Content-Type: application/json' \
       -d '{"email":"'"$mail"'","password":"Avant@12345","fullName":"Compte Doctor"}'
  reset="$(curl -s -m 20 -X POST "$GW/api/auth/password-reset/request" -H 'Content-Type: application/json' \
           -d '{"email":"'"$mail"'"}')"
  tok2="$(json_get "$reset" resetToken)"
  chk "POST password-reset/request" 202 "$(code "$GW/api/auth/password-reset/request" 15)"
  if [ -n "$tok2" ]; then
    chk "POST password-reset/confirm" 204 "$(curl -s -m 20 -o /dev/null -w '%{http_code}' -X POST \
        "$GW/api/auth/password-reset/confirm" -H 'Content-Type: application/json' \
        -d '{"token":"'"$tok2"'","newPassword":"Apres@12345"}')"
    out="$(curl -s -m 20 -X POST "$GW/api/auth/login" -H 'Content-Type: application/json' \
           -d '{"email":"'"$mail"'","password":"Apres@12345"}' -o /dev/null -w '%{http_code}')"
    chk "Login avec nouveau mot de passe" 200 "$out"
  else
    warn "Jeton de reset non exposé (PASSWORD_RESET_EXPOSE_TOKEN≠true) — flux non testé"
  fi
}

verify_db() {
  step "8/8  Contrôle base de données"
  db_read
  "$PY" - <<PYEOF
import psycopg, sys
env = dict(HOST="${DB_HOST}", PORT="${DB_PORT}", USER="${DB_USER}", PWD="${DB_PASSWORD}")
try:
    for db, q in (("ai_db","SELECT count(*) FROM documents"),
                  ("ai_db","SELECT count(*) FROM chunks"),
                  ("ai_db","SELECT count(*) FROM llm_calls"),
                  ("ticket_db","SELECT count(*) FROM audit_log")):
        with psycopg.connect(f"postgresql://{env['USER']}:{env['PWD']}@{env['HOST']}:{env['PORT']}/{db}", connect_timeout=5) as c:
            with c.cursor() as cur:
                cur.execute(q); print(f"  {db}.{q.split('FROM ')[1]} = {cur.fetchone()[0]}")
    with psycopg.connect(f"postgresql://{env['USER']}:{env['PWD']}@{env['HOST']}:{env['PORT']}/ai_db", connect_timeout=5) as c:
        with c.cursor() as cur:
            cur.execute("SELECT provider, count(*) FROM chunks GROUP BY 1")
            for p, n in cur.fetchall(): print(f"  chunks[{p}] = {n}")
except Exception as e:
    print("  [KO] base :", e); sys.exit(0)
PYEOF
}

status_table() {
  step "État des services"
  local p c
  for p in 8081 8082 8083 8084 "$GATEWAY_PORT"; do
    c="$(code "http://127.0.0.1:$p/actuator/health" 4)"
    [ "$c" = 200 ] && printf '%s\n' "${G}  [UP]${N}   :$p" || printf '%s\n' "${R}  [DOWN]${N} :$p ($c)"
  done
  c="$(code "http://127.0.0.1:8000/api/ai/health" 8)"
  [ "$c" = 200 ] && printf '%s\n' "${G}  [UP]${N}   :8000  $(curl -s -m 8 http://127.0.0.1:8000/api/ai/health | head -c 200)" \
                 || printf '%s\n' "${R}  [DOWN]${N} :8000 ($c)"
  c="$(code "http://127.0.0.1:3000/" 4)"
  [ "$c" = 200 ] && printf '%s\n' "${G}  [UP]${N}   :3000" || printf '%s\n' "${R}  [DOWN]${N} :3000 ($c)"
}

# ---------- Orchestration ----------
case "$ACTION" in
  stop)   stop_stack ;;
  status) status_table ;;
  verify) load_env_llm; verify_api; verify_db; status_table ;;
  start|all)
    check_prereq
    detect_ollama
    start_db
    build_backend
    build_frontend
    start_stack
    status_table
    verify_api
    verify_db
    ;;
  *) err "Usage : bash scripts/doctor.sh [all|start|stop|status|verify]"; exit 2 ;;
esac

printf '\n%s\n' "${B}============================================================${N}"
if [ "$FAIL" = 0 ]; then
  printf '%s\n' "${G}  STACK OPÉRATIONNELLE${N}"
else
  printf '%s\n' "${Y}  Des points restent en échec (voir [KO] ci-dessus)${N}"
fi
printf '%s\n' "  Frontend   http://localhost:3000"
printf '%s\n' "  Gateway    http://localhost:${GATEWAY_PORT}"
printf '%s\n' "  IA (docs)  http://localhost:8000/docs"
printf '%s\n' "  Logs       .run/logs/"
printf '%s\n' "  Arrêt      bash scripts/doctor.sh stop"
printf '%s\n' "${B}============================================================${N}"
exit "$FAIL"
