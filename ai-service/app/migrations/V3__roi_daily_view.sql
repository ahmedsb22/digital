-- V3 — Vue temps réel `v_roi_daily` (ADR 0004).
-- Lecture FinOps/ROI à la journée depuis ai_db, sans dépendre de l'entrepôt.
-- `mart_roi_daily` (dbt, schéma marts de smartdesk_dw) conserve l'historique
-- complet avec les tickets ; cette vue donne l'état temps réel côté service IA.
-- DROP + CREATE (et non CREATE OR REPLACE) : robuste même si une version
-- antérieure de la vue existait avec des colonnes/types différents.
DROP VIEW IF EXISTS v_roi_daily;

CREATE VIEW v_roi_daily AS
WITH calls AS (
    SELECT
        DATE(created_at)                                   AS report_date,
        COUNT(*)                                           AS total_calls,
        COUNT(*) FILTER (WHERE status = 'ok')              AS successful_calls,
        COUNT(*) FILTER (WHERE status <> 'ok')             AS failed_calls,
        COALESCE(SUM(prompt_tokens), 0)                    AS total_prompt_tokens,
        COALESCE(SUM(output_tokens), 0)                    AS total_output_tokens,
        COALESCE(SUM(cost_usd), 0)                         AS total_cost_usd,
        ROUND(AVG(latency_ms)::numeric, 1)                 AS avg_latency_ms
    FROM llm_calls
    GROUP BY DATE(created_at)
),
fb AS (
    SELECT
        DATE(created_at)                                   AS report_date,
        COUNT(*) FILTER (WHERE rating = 1)                 AS positive_feedback,
        COUNT(*) FILTER (WHERE rating = -1)                AS negative_feedback
    FROM feedback
    GROUP BY DATE(created_at)
)
SELECT
    COALESCE(c.report_date, f.report_date)                 AS report_date,
    COALESCE(c.total_calls, 0)                             AS total_calls,
    COALESCE(c.successful_calls, 0)                        AS successful_calls,
    COALESCE(c.failed_calls, 0)                            AS failed_calls,
    COALESCE(c.total_prompt_tokens, 0)                     AS total_prompt_tokens,
    COALESCE(c.total_output_tokens, 0)                     AS total_output_tokens,
    COALESCE(c.total_cost_usd, 0)                          AS total_cost_usd,
    COALESCE(c.avg_latency_ms, 0)                          AS avg_latency_ms,
    COALESCE(f.positive_feedback, 0)                       AS positive_feedback,
    COALESCE(f.negative_feedback, 0)                       AS negative_feedback,
    -- Proxy de valeur : chaque retour positif évite ~0.5 ticket résolu (ADR 0004).
    (COALESCE(f.positive_feedback, 0) * 0.5 * 25
        - COALESCE(c.total_cost_usd, 0))                   AS estimated_net_value
FROM calls c
FULL OUTER JOIN fb f ON c.report_date = f.report_date;