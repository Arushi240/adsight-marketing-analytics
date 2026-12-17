-- Campaign cost per acquisition, 2025 vs 2024
WITH yearly AS (
    SELECT
        campaign,
        strftime('%Y', date)                               AS yr,
        SUM(spend) / NULLIF(SUM(conversions), 0)           AS cpa
    FROM marketing_daily
    GROUP BY campaign, yr
)
SELECT
    a.campaign,
    ROUND(a.cpa, 2)                                         AS cpa_2024,
    ROUND(b.cpa, 2)                                         AS cpa_2025,
    ROUND((b.cpa - a.cpa) / a.cpa * 100, 1)                 AS change_pct
FROM yearly a
JOIN yearly b ON a.campaign = b.campaign AND a.yr = '2024' AND b.yr = '2025'
ORDER BY change_pct DESC;
