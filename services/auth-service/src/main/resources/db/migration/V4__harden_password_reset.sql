-- Le jeton de réinitialisation n'est plus stocké en clair : la colonne `token`
-- contient désormais son empreinte SHA-256 (64 caractères hexadécimaux).
ALTER TABLE password_reset_tokens
    ALTER COLUMN token TYPE VARCHAR(64);

ALTER TABLE password_reset_tokens
    ADD COLUMN IF NOT EXISTS used_at TIMESTAMPTZ;

ALTER TABLE password_reset_tokens
    ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT now();

CREATE INDEX IF NOT EXISTS idx_reset_user ON password_reset_tokens (user_id);
