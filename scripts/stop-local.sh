#!/usr/bin/env bash
# Arrête les processus lancés par scripts/run-local.sh (PostgreSQL reste actif).
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

for pidfile in .run/pids/*.pid; do
  [ -e "$pidfile" ] || continue
  pid="$(cat "$pidfile" 2>/dev/null)"
  name="$(basename "$pidfile" .pid)"
  if [ -n "${pid:-}" ] && kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null && echo "✓ ${name} arrêté (pid ${pid})"
  else
    echo "· ${name} déjà arrêté"
  fi
  rm -f "$pidfile"
done

echo "PostgreSQL local reste actif (.pgdata). Utilisez pgserver pour l'arrêter si besoin."
