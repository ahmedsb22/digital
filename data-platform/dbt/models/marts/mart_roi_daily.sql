{{ config(materialized='table') }}

WITH daily_tickets AS (
    SELECT
        DATE(created_at) AS report_date,
        COUNT(*) AS total_tickets,
        COUNT(CASE WHEN status = 'RESOLVED' THEN 1 END) AS resolved_tickets,
        AVG(EXTRACT(EPOCH FROM (resolved_at - created_at)) / 3600) AS avg_mttr_hours
    FROM {{ ref('stg_tickets') }}
    WHERE created_at >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY DATE(created_at)
),
daily_llm AS (
    SELECT
        DATE(created_at) AS report_date,
        COUNT(*) AS total_calls,
        COUNT(CASE WHEN status = 'ok' THEN 1 END) AS successful_calls,
        SUM(cost_usd) AS total_cost_usd,
        AVG(latency_ms) AS avg_latency_ms
    FROM {{ ref('stg_llm_calls') }}
    WHERE created_at >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY DATE(created_at)
),
daily_feedback AS (
    SELECT
        DATE(created_at) AS report_date,
        COUNT(CASE WHEN rating = 1 THEN 1 END) AS positive_feedback,
        COUNT(CASE WHEN rating = -1 THEN 1 END) AS negative_feedback
    FROM dblink(
        'host={{ var("ai_db_host", "localhost") }} dbname=ai_db user={{ var("db_user", "support") }} password={{ var("db_password", "support_pass") }}',
        'SELECT created_at, rating FROM feedback'
    ) AS t(created_at timestamptz, rating smallint)
    WHERE created_at >= CURRENT_DATE - INTERVAL '30 days'
    GROUP BY DATE(created_at)
)
SELECT
    t.report_date,
    t.total_tickets,
    t.resolved_tickets,
    t.avg_mttr_hours,
    l.total_calls,
    l.successful_calls,
    l.total_cost_usd,
    l.avg_latency_ms,
    f.positive_feedback,
    f.negative_feedback,
    -- ROI estimé : tickets résolus × temps économisé × coût horaire - coût LLM
    (t.resolved_tickets * 0.5 * 25 - COALESCE(l.total_cost_usd, 0)) AS daily_net_value_eur,
    CASE
        WHEN l.total_cost_usd > 0
        THEN (t.resolved_tickets * 0.5 * 25 - l.total_cost_usd) / l.total_cost_usd
        ELSE 0
    END AS daily_roi_ratio
FROM daily_tickets t
LEFT JOIN daily_llm l ON t.report_date = l.report_date
LEFT JOIN daily_feedback f ON t.report_date = f.report_date
ORDER BY t.report_date DESC
