-- New vs returning customer revenue by month
SELECT
    strftime('%Y-%m', order_date)                                           AS month,
    ROUND(SUM(CASE WHEN is_new_customer = 1 THEN order_value END), 0)       AS new_customer_revenue,
    ROUND(SUM(CASE WHEN is_new_customer = 0 THEN order_value END), 0)       AS returning_customer_revenue,
    ROUND(100.0 * SUM(CASE WHEN is_new_customer = 0 THEN order_value END)
          / SUM(order_value), 1)                                            AS returning_share_pct
FROM orders
GROUP BY month
ORDER BY month;
