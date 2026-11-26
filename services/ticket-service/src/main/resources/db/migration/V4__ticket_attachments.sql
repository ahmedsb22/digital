CREATE TABLE IF NOT EXISTS ticket_attachments (
    id            UUID PRIMARY KEY,
    ticket_id     UUID NOT NULL REFERENCES tickets(id) ON DELETE CASCADE,
    stored_name   VARCHAR(120) NOT NULL,
    original_name VARCHAR(255) NOT NULL,
    content_type  VARCHAR(120),
    size_bytes    BIGINT NOT NULL,
    uploaded_by   UUID NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_attachments_ticket
    ON ticket_attachments (ticket_id, created_at);
