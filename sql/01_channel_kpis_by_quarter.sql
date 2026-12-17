-- Channel KPIs by quarter (spend, revenue, CPA, ROAS)
SELECT
    channel,
    strftime('%Y', date) || '-Q' || ((CAST(strftime('%m', date) AS INTEGER) + 2) / 3) AS quarter,
    ROUND(SUM(spend), 0)                                  AS spend_eur,
    ROUND(SUM(revenue), 0)                                AS revenue_eur,
    SUM(conversions)                                      AS orders,
    ROUND(SUM(spend) / NULLIF(SUM(conversions), 0), 2)    AS cpa_eur,
    ROUND(SUM(revenue) / NULLIF(SUM(spend), 0), 2)        AS roas
FROM marketing_daily
GROUP BY channel, quarter
ORDER BY channel, quarter;
