#!/usr/bin/env bash
# Superviseur du tunnel public : relance Cloudflare Tunnel s'il tombe.
#
# Ce script est prévu pour tourner en continu (machine allumée). Sur une
# machine 24 h/24, le lancer au démarrage (Planificateur de tâches Windows,
# systemd sur Linux) garantit une URL publique permanente.
#
# Usage : bash scripts/serve-public.sh
#         (l'URL courante est toujours dans .run/tunnel.url)
set -uo pipefail

mkdir -p .run
echo $$ > .run/serve-public.pid
echo "=== superviseur public démarré $(date '+%Y-%m-%d %H:%M:%S') ===" >> .run/public.log

while true; do
  bash scripts/tunnel-cloudflare.sh
  status=$?
  echo "$(date '+%Y-%m-%d %H:%M:%S') tunnel arrêté (code $status), relance dans 5 s" >> .run/public.log
  sleep 5
done
