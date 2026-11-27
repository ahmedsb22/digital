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
