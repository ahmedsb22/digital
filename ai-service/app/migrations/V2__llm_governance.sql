-- V2 — Gouvernance FinOps : journal des appels LLM + retours utilisateurs.
-- `cost_usd` est estimé à l'insertion (voir app/pricing.py) ; `is_synthetic`
-- permet d'exclure les données de démonstration du ROI (ADR 0004).
CREATE TABLE IF NOT EXISTS llm_calls (
  id              BIGSERIAL PRIMARY KEY,
  request_id      UUID NOT NULL,
  session_id      UUID,
  user_id         TEXT,
  route           TEXT NOT NULL,
  provider        TEXT NOT NULL,
  model           TEXT NOT NULL,
  status          TEXT NOT NULL,
  fallback_from   TEXT,
  latency_ms      INTEGER NOT NULL,
  prompt_tokens   INTEGER,
  output_tokens   INTEGER,
  cost_usd        NUMERIC(12,6) DEFAULT 0,
  is_synthetic    BOOLEAN NOT NULL DEFAULT false,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_llm_calls_created ON llm_calls (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_llm_calls_provider ON llm_calls (provider, status);
-- Compat ascendante : ajoute la colonne si la table existait avant cette version.
ALTER TABLE llm_calls ADD COLUMN IF NOT EXISTS is_synthetic BOOLEAN NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS feedback (
  id          BIGSERIAL PRIMARY KEY,
  request_id  UUID NOT NULL,
  session_id  UUID,
  user_id     TEXT,
  rating      SMALLINT NOT NULL CHECK (rating IN (-1, 1)),
  comment     TEXT,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (request_id, user_id)
);
CREATE INDEX IF NOT EXISTS idx_feedback_request ON feedback (request_id);