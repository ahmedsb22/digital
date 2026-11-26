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
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS idx_llm_calls_created ON llm_calls (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_llm_calls_provider ON llm_calls (provider, status);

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
