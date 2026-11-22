CREATE TABLE tickets (
    id               UUID PRIMARY KEY,
    reference        VARCHAR(20)  NOT NULL UNIQUE,
    title            VARCHAR(200) NOT NULL,
    description      TEXT         NOT NULL,
    category         VARCHAR(30)  NOT NULL,
    priority         VARCHAR(20)  NOT NULL,
    status           VARCHAR(20)  NOT NULL,
    created_by_id    UUID         NOT NULL,
    created_by_name  VARCHAR(150) NOT NULL,
    created_by_email VARCHAR(180) NOT NULL,
    assigned_to_id   UUID,
    assigned_to_name VARCHAR(150),
    ai_suggestion    TEXT,
    resolution_note  TEXT,
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    resolved_at      TIMESTAMPTZ
);

CREATE INDEX idx_tickets_status ON tickets (status);
CREATE INDEX idx_tickets_priority ON tickets (priority);
CREATE INDEX idx_tickets_created_by ON tickets (created_by_id);
CREATE INDEX idx_tickets_assigned_to ON tickets (assigned_to_id);
CREATE INDEX idx_tickets_created_at ON tickets (created_at DESC);

CREATE TABLE ticket_comments (
    id          UUID PRIMARY KEY,
    ticket_id   UUID         NOT NULL REFERENCES tickets (id) ON DELETE CASCADE,
    author_id   UUID         NOT NULL,
    author_name VARCHAR(150) NOT NULL,
    content     TEXT         NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_ticket_comments_ticket ON ticket_comments (ticket_id, created_at);
