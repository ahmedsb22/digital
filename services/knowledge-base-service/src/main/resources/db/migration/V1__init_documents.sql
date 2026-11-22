CREATE TABLE documents (
    id                 UUID PRIMARY KEY,
    title              VARCHAR(250) NOT NULL,
    category           VARCHAR(80)  NOT NULL,
    stored_filename    VARCHAR(150) NOT NULL,
    original_filename  VARCHAR(250) NOT NULL,
    content_type       VARCHAR(150),
    size_bytes         BIGINT       NOT NULL,
    uploaded_by_id     UUID,
    uploaded_by_name   VARCHAR(150),
    status             VARCHAR(20)  NOT NULL,
    chunk_count        INTEGER      NOT NULL DEFAULT 0,
    embedding_provider VARCHAR(120),
    error_message      TEXT,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_documents_status ON documents (status);
CREATE INDEX idx_documents_category ON documents (category);
