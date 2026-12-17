-- Top 20 customers by lifetime value, with acquisition channel
SELECT
    o.customer_id,
    c.acquisition_channel,
    c.first_order_date,
    COUNT(*)                    AS orders,
    ROUND(SUM(o.order_value), 2) AS lifetime_value_eur,
    MAX(o.order_date)           AS last_order_date
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
GROUP BY o.customer_id
ORDER BY lifetime_value_eur DESC
LIMIT 20;
