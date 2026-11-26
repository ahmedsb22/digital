#!/usr/bin/env bash
set -euo pipefail

echo "📦 Installation de la plateforme data..."

# Créer la base DW
docker compose exec -T postgres psql -U support -c "CREATE DATABASE smartdesk_dw;" 2>/dev/null || true

# Installer dbt
pip install dbt-postgres

# Installer les dépendances dbt
cd data-platform/dbt
dbt deps

# Exécuter les modèles
dbt run

# Exécuter les tests
dbt test

echo "✅ Plateforme data prête"
echo "   Metabase : http://localhost:3030"
echo "   Données : smartdesk_dw.marts.mart_roi_daily"
