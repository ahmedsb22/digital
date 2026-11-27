{{ config(materialized='view') }}

SELECT
    id,
    request_id,
    session_id,
    user_id,
    route,
    provider,
    model,
    status,
    fallback_from,
    latency_ms,
    prompt_tokens,
    output_tokens,
    cost_usd,
    created_at
FROM dblink(
    'host={{ var("ai_db_host", "localhost") }} dbname=ai_db user={{ var("db_user", "support") }} password={{ var("db_password", "support_pass") }}',
    'SELECT * FROM llm_calls'
) AS t(
    id bigint,
    request_id uuid,
    session_id uuid,
    user_id text,
    route text,
    provider text,
    model text,
    status text,
    fallback_from text,
    latency_ms integer,
    prompt_tokens integer,
    output_tokens integer,
    cost_usd numeric,
    created_at timestamptz
)
