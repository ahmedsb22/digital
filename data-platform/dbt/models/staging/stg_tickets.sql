-- staging des tickets depuis ticket_db
{{ config(materialized='view') }}

SELECT
    id AS ticket_id,
    reference,
    title,
    description,
    status,
    priority,
    category,
    created_by_id,
    assigned_to_id,
    created_at,
    updated_at,
    resolved_at
FROM dblink(
    'host={{ var("ticket_db_host", "localhost") }} dbname=ticket_db user={{ var("db_user", "support") }} password={{ var("db_password", "support_pass") }}',
    'SELECT id, reference, title, description, status, priority, category, created_by_id, assigned_to_id, created_at, updated_at, resolved_at FROM tickets'
) AS t(
    id uuid,
    reference text,
    title text,
    description text,
    status text,
    priority text,
    category text,
    created_by_id uuid,
    assigned_to_id uuid,
    created_at timestamptz,
    updated_at timestamptz,
    resolved_at timestamptz
)
