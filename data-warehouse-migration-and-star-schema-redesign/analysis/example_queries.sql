-- Example reports on the star schema. Run against warehouse.db after `python -m dwm all`.

-- 1. Monthly net revenue from completed orders
SELECT d.year, d.month, ROUND(SUM(f.net_amount), 2) AS net_revenue
FROM fact_sales f
JOIN dim_date d ON d.date_key = f.date_key
WHERE f.status = 'COMPLETE'
GROUP BY d.year, d.month
ORDER BY d.year, d.month;

-- 2. Revenue and average discount by product category
SELECT p.category,
       ROUND(SUM(f.net_amount), 2)                           AS net_revenue,
       ROUND(100.0 * SUM(f.discount_amount) / SUM(f.gross_amount), 2) AS avg_discount_pct
FROM fact_sales f
JOIN dim_product p ON p.product_sk = f.product_sk
WHERE f.status = 'COMPLETE'
GROUP BY p.category
ORDER BY net_revenue DESC;

-- 3. Cancellation and return rate by customer segment
SELECT c.segment,
       COUNT(*)                                                         AS lines,
       ROUND(100.0 * SUM(f.status = 'CANCELLED') / COUNT(*), 1)         AS cancelled_pct,
       ROUND(100.0 * SUM(f.status = 'RETURNED') / COUNT(*), 1)          AS returned_pct
FROM fact_sales f
JOIN dim_customer c ON c.customer_sk = f.customer_sk
GROUP BY c.segment;

-- 4. Weekend vs weekday order volume
SELECT CASE d.is_weekend WHEN 1 THEN 'weekend' ELSE 'weekday' END AS day_type,
       COUNT(DISTINCT f.order_ref)                                     AS orders
FROM fact_sales f
JOIN dim_date d ON d.date_key = f.date_key
GROUP BY day_type;

-- 5. Top 10 customers by completed net revenue
SELECT c.customer_code, c.customer_name, c.city, ROUND(SUM(f.net_amount), 2) AS net_revenue
FROM fact_sales f
JOIN dim_customer c ON c.customer_sk = f.customer_sk
WHERE f.status = 'COMPLETE'
GROUP BY c.customer_sk
ORDER BY net_revenue DESC
LIMIT 10;
