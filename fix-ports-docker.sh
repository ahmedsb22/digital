#!/usr/bin/env bash
# =============================================================================
# fix-ports-docker.sh — SmartDesk : libère les ports puis relance la stack Docker
# =============================================================================
# Résout l'erreur :
#   "failed to bind host port 0.0.0.0:8084/tcp: address already in use"
# Cause : la stack LOCALE (run-local.sh : jars Java, uvicorn, Vite) ou un
# processus Windows (java.exe) tourne encore et occupe 8081-8084 / 8000 / 3000,
# pendant que Docker veut publier les mêmes ports pour les conteneurs.
#
# Ce script, à exécuter DANS WSL (Ubuntu) :
#   1) arrête la stack locale ciblée (jars, uvicorn, vite, watchdogs) ;
#   2) arrête côté Windows uniquement java/node/python qui écoutent sur ces ports ;
#   3) fait `docker compose down` (les VOLUMES de données sont conservés) ;
#   4) attend que les ports soient réellement libres ;
#   5) relance `docker compose up -d` (images déjà construites, BUILD=1 pour rebuilder) ;
#   6) attend les healthchecks et affiche l'état + les URLs.
#
# Usage :
#   bash fix-ports-docker.sh                 # fix + relance
#   BUILD=1 bash fix-ports-docker.sh         # fix + relance avec reconstruction images
#   PROJECT=/chemin/vers/futur1 bash fix-ports-docker.sh
# =============================================================================
set -uo pipefail

PROJECT="${PROJECT:-${1:-/mnt/c/Users/user/Desktop/futur1}}"
BUILD="${BUILD:-0}"
if [ -d "$PROJECT" ]; then cd "$PROJECT" || exit 1; fi
if [ ! -f docker-compose.yml ]; then
  echo "✗ docker-compose.yml introuvable dans $(pwd)"
  echo "  Lancez le script depuis le dossier du projet ou : PROJECT=/mnt/c/Users/user/Desktop/futur1 bash $0"
  exit 1
fi

log()  { printf '%s\n' "$*"; }
ok()   { printf '✓ %s\n' "$*"; }
warn() { printf '⚠️  %s\n' "$*"; }

# Ports applicatifs du projet (8084 = notification-service = l'erreur constatée).
PORTS_APP=(8081 8082 8083 8084 8085 8000 3000)
PORTS_LIST="${PORTS_APP[*]}"
COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.prebuilt.yml)

busy() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
running() { curl -sf -m 5 "$1" >/dev/null 2>&1; }

# Lit une variable du .env (sans les \r éventuels).
env_val() {
  local key="$1" def="${2:-}" v=""
  if [ -f .env ]; then
    v="$(tr -d '\r' < .env | sed -n "s/^${key}=//p" | tail -1)"
  fi
  printf '%s' "${v:-$def}"
}

PG_PORT="$(env_val POSTGRES_HOST_PORT 5433)"
GW_PORT="$(env_val GATEWAY_HOST_PORT 8088)"
AI_PORT="$(env_val AI_HOST_PORT 8000)"
FE_PORT="$(env_val FRONTEND_HOST_PORT 3000)"

# Compose v2 requis (Docker Desktop) ; repli sur docker-compose v1 si présent.
if docker compose version >/dev/null 2>&1; then
  DC() { docker compose "${COMPOSE_FILES[@]}" "$@"; }
elif command -v docker-compose >/dev/null 2>&1; then
  DC() { docker-compose "${COMPOSE_FILES[@]}" "$@"; }
else
  echo "✗ Ni 'docker compose' ni 'docker-compose' disponibles. Démarrez Docker Desktop (WSL integration ON)."
  exit 1
fi

echo "============================================================="
echo " 1/6  Arrêt de la stack locale (JVM, uvicorn, Vite, watchdogs)"
echo "============================================================="
# 1.a) Script d'arrêt du projet s'il existe (ne touche PAS à PostgreSQL local).
if [ -f scripts/stop-local.sh ]; then
  bash scripts/stop-local.sh >/dev/null 2>&1 || true
fi
# 1.b) Filets de sécurité : motifs précis du projet uniquement.
pkill -f "auth-service-1.0.0.jar|ticket-service-1.0.0.jar|knowledge-base-service-1.0.0.jar|notification-service-1.0.0.jar|api-gateway-1.0.0.jar" 2>/dev/null || true
pkill -f "uvicorn app.main:app"                       2>/dev/null || true
pkill -f "frontend/node_modules.*vite"                2>/dev/null || true
pkill -f "watchdog-public.sh"                         2>/dev/null || true
pkill -f "SmartDesk-AutoStart"                        2>/dev/null || true
pkill -f "scripts/run-local.sh"                       2>/dev/null || true
ok "Processus locaux SmartDesk arrêtés"

echo
echo "============================================================="
echo " 2/6  Côté Windows : libération des ports par java/node/python"
echo "============================================================="
if command -v powershell.exe >/dev/null 2>&1; then
  # On ne tue QUE java/javaw/node/python à l'écoute sur les ports du projet.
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
}' 2>/dev/null | while IFS= read -r line; do
    case "$line" in
      KILL*) ok "Windows : $line" ;;
      KEEP*) warn "Windows : $line (conservé, non-SmartDesk)" ;;
    esac
  done
else
  warn "powershell.exe indisponible : impossible d'inspecter les ports côté Windows"
fi

echo
echo "============================================================="
echo " 3/6  docker compose down (volumes conservés)"
echo "============================================================="
DC down --remove-orphans >/dev/null 2>&1 || true
ok "Conteneurs smartdesk arrêtés et supprimés (données conservées)"

echo
echo "============================================================="
echo " 4/6  Attente de libération des ports (${PORTS_LIST})"
echo "============================================================="
free=0
for _ in $(seq 1 40); do
  free=1
  for p in "${PORTS_APP[@]}"; do
    if busy "$p"; then free=0; fi
  done
  [ "$free" = "1" ] && break
  sleep 1
done
if [ "$free" = "1" ]; then
  ok "Tous les ports applicatifs sont libres"
else
  still=""
  for p in "${PORTS_APP[@]}"; do busy "$p" && still="$still $p"; done
  warn "Ports encore occupés :${still}"
  echo "   → WSL      : ss -ltnp | grep -E ':(${PORTS_LIST// /|})'"
  if command -v powershell.exe >/dev/null 2>&1; then
    echo "   → Windows  : powershell.exe \"Get-NetTCPConnection -LocalPort PORT -State Listen\""
    echo "   → Si le tenant est 'com.docker.backend.exe' : redémarrez Docker Desktop, puis relancez ce script."
  fi
  echo "   On tente quand même le démarrage Docker…"
fi

echo
echo "============================================================="
echo " 5/6  docker compose up (profil core)"
echo "============================================================="
UP_ARGS=(up -d)
[ "$BUILD" = "1" ] && UP_ARGS+=(--build)
DC "${UP_ARGS[@]}" || {
  warn "docker compose up a signalé une erreur — état des conteneurs :"
  DC ps -a 2>/dev/null || true
  echo "   Logs d'un service : docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml logs --tail 50 <service>"
  exit 1
}

echo
echo "============================================================="
echo " 6/6  Attente des healthchecks (max ~5 min)"
echo "============================================================="
declare -A HEALTH=(
  ["postgres"]="tcp:${PG_PORT}"
  ["auth-service"]="http:http://127.0.0.1:8081/actuator/health"
  ["ticket-service"]="http:http://127.0.0.1:8082/actuator/health"
  ["knowledge-base-service"]="http:http://127.0.0.1:8083/actuator/health"
  ["notification-service"]="http:http://127.0.0.1:8084/actuator/health"
  ["api-gateway"]="http:http://127.0.0.1:${GW_PORT}/actuator/health"
  ["ai-assistant-service"]="http:http://127.0.0.1:${AI_PORT}/api/ai/health"
  ["frontend"]="http:http://127.0.0.1:${FE_PORT}/"
)
# La passerelle Docker peut aussi être sur 8080 selon le .env : on accepte les deux.
GW_ALT="8080"
check_one() {
  local name="$1" spec="$2" target="${spec#*:}" kind="${spec%%:*}"
  case "$kind" in
    tcp) busy "$target" ;;
    http)
      if running "$target"; then return 0; fi
      if [ "$name" = "api-gateway" ] && running "http://127.0.0.1:${GW_ALT}/actuator/health"; then
        GW_PORT="$GW_ALT"; return 0
      fi
      return 1 ;;
  esac
}
all_up=0
for i in $(seq 1 60); do
  all_up=1
  for name in "${!HEALTH[@]}"; do
    check_one "$name" "${HEALTH[$name]}" || all_up=0
  done
  [ "$all_up" = "1" ] && break
  if [ $((i % 6)) -eq 0 ]; then
    printf '   … tentative %s/60 : ' "$i"
    for name in "${!HEALTH[@]}"; do
      if check_one "$name" "${HEALTH[$name]}"; then printf '%s=OK ' "$name"; else printf '%s=… ' "$name"; fi
    done
    echo
  fi
  sleep 5
done

echo
echo "============================================================="
if [ "$all_up" = "1" ]; then
  echo "  ✅ STACK DOCKER OPÉRATIONNELLE"
else
  echo "  ⚠️  Certains services ne répondent pas encore"
fi
echo "============================================================="
DC ps 2>/dev/null || true
echo
if [ "$all_up" = "1" ]; then
  ok "Frontend            http://localhost:${FE_PORT}"
  ok "API gateway         http://localhost:${GW_PORT}  (racine → frontend, /api/**)"
  ok "Service IA (docs)   http://localhost:${AI_PORT}/docs"
  ok "PostgreSQL          127.0.0.1:${PG_PORT}  (support / support_pass)"
  echo
  echo "Commandes utiles :"
  echo "  Logs       : docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml logs -f <service>"
  echo "  État       : docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml ps"
  echo "  Arrêt      : docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml down"
  echo "  Rebuild    : BUILD=1 bash fix-ports-docker.sh   (ou bash scripts/docker-build-safe.sh)"
  exit 0
else
  warn "Diagnostics :"
  echo "  docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml ps -a"
  echo "  docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml logs --tail 50 knowledge-base-service"
  exit 1
fi
