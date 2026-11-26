-- Test : le ROI ne doit pas être négatif sur les 7 derniers jours
SELECT *
FROM {{ ref('mart_roi_daily') }}
WHERE report_date >= CURRENT_DATE - INTERVAL '7 days'
  AND daily_net_value_eur < 0
