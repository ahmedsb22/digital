{{ config(materialized='view') }}

SELECT
    created_at,
    rating
FROM dblink(
    'host={{ var("ai_db_host", "localhost") }} dbname=ai_db user={{ var("db_user", "support") }} password={{ var("db_password", "support_pass") }}',
    'SELECT created_at, rating FROM feedback'
) AS t(
    created_at timestamptz,
    rating smallint
)