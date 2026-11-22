-- Une base par microservice (auth_db est créée par POSTGRES_DB).
-- Les schémas sont gérés par Flyway côté Spring Boot et par app/db.py côté IA.
CREATE DATABASE ticket_db OWNER support;
CREATE DATABASE kb_db OWNER support;
CREATE DATABASE notification_db OWNER support;
CREATE DATABASE ai_db OWNER support;

-- Extension pgvector requise par la recherche sémantique du service IA.
\connect ai_db
CREATE EXTENSION IF NOT EXISTS vector;
