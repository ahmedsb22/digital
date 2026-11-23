#!/usr/bin/env bash
# Superviseur ngrok avec domaine statique gratuit.
#
# Le domaine doit être celui ATTRIBUÉ par ngrok dans le dashboard (pas un
# sous-domaine personnalisé, réservé aux offres payantes). Le superviseur
# relance le tunnel après un arrêt en réutilisant le même domaine, donc la même
# URL. La machine doit rester allumée.
#
# Usage :
#   NGROK_DOMAIN=<domaine-attribué>.ngrok-free.app bash scripts/serve-ngrok.sh
set -uo pipefail

if [ -z "${NGROK_DOMAIN:-}" ]; then
  echo "✗ NGROK_DOMAIN est requis."
  echo "  Copier le domaine statique gratuit sur https://dashboard.ngrok.com/domains"
  echo "  puis : NGROK_DOMAIN=<ce-domaine> bash scripts/serve-ngrok.sh"
  exit 1
fi
export NGROK_DOMAIN
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1
mkdir -p .run
echo "=== superviseur ngrok démarré $(date '+%Y-%m-%d %H:%M:%S') — $NGROK_DOMAIN ===" >> .run/public.log

while true; do
  bash scripts/tunnel-ngrok.sh
  status=$?
  echo "$(date '+%Y-%m-%d %H:%M:%S') ngrok arrêté (code $status), relance dans 5 s" >> .run/public.log
  sleep 5
done
