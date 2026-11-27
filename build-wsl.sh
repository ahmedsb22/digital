#!/usr/bin/env bash
# =============================================================================
# build-wsl.sh — SmartDesk : build complet sous WSL (jars Maven + frontend Vite)
# =============================================================================
# À exécuter DANS WSL :
#   bash build-wsl.sh                  # jars + frontend
#   SKIP_FRONTEND=1 bash build-wsl.sh  # uniquement les jars Maven
#   SKIP_JAVA=1 bash build-wsl.sh      # uniquement le frontend
#   PROJECT=/mnt/c/Users/user/Desktop/futur1 bash build-wsl.sh
#
# Résout en particulier l'erreur « Fatal error compiling: error: release version
# 21 not supported » : le script force JAVA_HOME vers un JDK 21 Linux et place
# son bin/ en tête de PATH (le mvn Windows de Scoop utilisait un JDK 17).
# =============================================================================
set -uo pipefail

# Projet : dossier courant s'il s'agit du repo, sinon chemin par défaut.
if [ -f docker-compose.yml ] && [ -d services ]; then
  PROJECT="$(pwd)"
else
  PROJECT="${PROJECT:-${1:-/mnt/c/Users/user/Desktop/futur1}}"
fi
if [ ! -f "$PROJECT/pom.xml" ]; then
  echo "✗ pom.xml introuvable dans $PROJECT"
  echo "  Placez-vous dans le projet ou : PROJECT=/mnt/c/Users/user/Desktop/futur1 bash $0"
  exit 1
fi
cd "$PROJECT"

log()  { printf '%s\n' "$*"; }
ok()   { printf '✓ %s\n' "$*"; }
warn() { printf '⚠️  %s\n' "$*"; }
die()  { printf '✗ %s\n' "$*" >&2; exit 1; }
mkdir -p .run/logs

java_major() { "$1" -version 2>&1 | awk -F'"' '/version/{print $2}' | cut -d. -f1; }

# ---------------------------------------------------------------------------
# 1) Résolution d'un JDK 21 LINUX (jamais un JDK Windows via /mnt/c).
# ---------------------------------------------------------------------------
JDK21=""
if command -v javac >/dev/null 2>&1; then
  case "$(command -v javac)" in
    /mnt/c/*|/mnt/*/java*) warn "javac pointe vers Windows ($(command -v javac)) : on cherche un JDK 21 Linux…" ;;
    *) [ "$(java_major javac)" = "21" ] && JDK21="$(dirname "$(dirname "$(command -v javac)")")" ;;
  esac
fi
if [ -z "$JDK21" ]; then
  for d in /usr/lib/jvm/*; do
    if [ -x "$d/bin/javac" ] && [ "$(java_major "$d/bin/javac")" = "21" ]; then JDK21="$d"; break; fi
  done
fi
if [ -n "$JDK21" ]; then
  export JAVA_HOME="$JDK21"
  export PATH="$JAVA_HOME/bin:$PATH"
  ok "JAVA_HOME=$JAVA_HOME (JDK $(java_major "$JAVA_HOME/bin/javac"))"
else
  warn "Aucun JDK 21 Linux trouvé : sudo apt install -y openjdk-21-jdk maven"
  warn "Le build va probablement échouer (« release version 21 not supported »)."
fi

if command -v mvn >/dev/null 2>&1; then
  case "$(command -v mvn)" in
    /mnt/c/*) warn "mvn est la version Windows ($(command -v mvn)). Recommandé : sudo apt install -y maven" ;;
    *) ok "maven : $(mvn -v 2>/dev/null | head -1)" ;;
  esac
else
  die "maven absent : sudo apt install -y maven"
fi

# ---------------------------------------------------------------------------
# 2) Build Maven (5 services + common) — tests désactivés.
# ---------------------------------------------------------------------------
status=0
if [ "${SKIP_JAVA:-0}" != "1" ]; then
  log "→ mvn -DskipTests package (logs : .run/build.log)…"
  if mvn -DskipTests package > .run/build.log 2>&1; then
    ok "Build Maven terminé"
    grep -E "^\[INFO\] SmartDesk|BUILD SUCCESS" .run/build.log | tail -8 || true
  else
    status=1
    warn "Échec du build Maven — dernières lignes de .run/build.log :"
    tail -40 .run/build.log
    echo
    echo "   Si vous voyez « release version 21 not supported » :"
    echo "     sudo apt install -y openjdk-21-jdk && sudo update-alternatives --install /usr/bin/java java \$(ls -d /usr/lib/jvm/java-21-openjdk-*/bin/java | head -1) 21"
    echo "     sudo update-alternatives --install /usr/bin/javac javac \$(ls -d /usr/lib/jvm/java-21-openjdk-*/bin/javac | head -1) 21"
    echo "   Si vous voyez des erreurs réseau Maven : relancez (cache ~/.m2 à remplir) ou copiez C:\\Users\\<user>\\.m2 vers ~/.m2"
  fi
  echo
  echo "  Artefacts :"
  for m in common auth-service ticket-service knowledge-base-service notification-service api-gateway; do
    jar=$(find "common" "services/${m}/target" -maxdepth 2 -name "${m}-1.0.0.jar" 2>/dev/null | head -1)
    [ -z "$jar" ] && jar="services/${m}/target/${m}-1.0.0.jar"
    if [ -f "$jar" ]; then
      ok "$(printf '%-28s %8s' "$jar" "$(du -h "$jar" | cut -f1)")"
    fi
  done
fi

# ---------------------------------------------------------------------------
# 3) Frontend (npm ci + vite build → dist/ pour le mode Docker prebuilt).
# ---------------------------------------------------------------------------
if [ "${SKIP_FRONTEND:-0}" != "1" ]; then
  if ! command -v npm >/dev/null 2>&1; then
    warn "npm absent : installez Node.js 20+ (ex. : nvm) puis relancez"
  else
    cd frontend || die "frontend/ introuvable"
    if [ ! -d node_modules ]; then
      log "→ npm ci (première installation, quelques minutes)…"
      npm ci --no-audit --no-fund || npm install --no-audit --no-fund || warn "npm ci/install a échoué"
    fi
    if [ -d node_modules ]; then
      log "→ npm run build (vite → dist/)…"
      if npm run build; then
        ok "Frontend construit : frontend/dist/index.html"
        [ -f dist/index.html ] && ok "$(printf '%-28s %8s' "frontend/dist/" "$(du -sh dist | cut -f1)")"
      else
        status=1
        warn "Échec du build Vite (voir le message npm ci-dessus)"
      fi
    fi
    cd "$PROJECT" || exit 1
  fi
fi

echo
if [ "$status" = "0" ]; then
  ok "BUILD TERMINÉ — suite :"
  echo "  Mode local  : bash scripts/run-local.sh"
  echo "  Mode Docker : docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml --profile core up -d"
else
  warn "BUILD INCOMPLET — corrigez les erreurs ci-dessus puis relancez."
fi
exit $status
