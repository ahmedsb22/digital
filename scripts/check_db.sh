#!/usr/bin/env bash
set -u
docker exec smartdesk-postgres-1 psql -U support -d postgres -Atc "select datname from pg_database where datname in ('auth_db','ticket_db','kb_db','notification_db','ai_db') order by 1"
docker exec smartdesk-postgres-1 psql -U support -d ai_db -Atc "select extname from pg_extension where extname='vector'"
