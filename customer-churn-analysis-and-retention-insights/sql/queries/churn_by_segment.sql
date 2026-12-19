-- Monthly churn hazard by customer attribute: cancellations per active
-- customer-month. Lifetime churn share would penalise older segments simply
-- for having been around longer, so the hazard is the fairer comparison.
WITH exposure AS (
    SELECT c.customer_id, c.channel, c.plan, c.region,
           CASE c.signup_discount WHEN 1 THEN 'discount' ELSE 'full_price' END AS signup_offer,
           COUNT(a.month)                      AS months_active,
           MAX(x.customer_id IS NOT NULL)      AS churned
    FROM customers c
    JOIN activity_monthly a ON a.customer_id = c.customer_id
    LEFT JOIN cancellations x ON x.customer_id = c.customer_id
    GROUP BY c.customer_id
),
long AS (
    SELECT 'channel' AS dimension, channel AS segment, months_active, churned FROM exposure
    UNION ALL SELECT 'plan', plan, months_active, churned FROM exposure
    UNION ALL SELECT 'region', region, months_active, churned FROM exposure
    UNION ALL SELECT 'signup_offer', signup_offer, months_active, churned FROM exposure
)
SELECT dimension,
       segment,
       COUNT(*)                                       AS customers,
       SUM(churned)                                   AS churned,
       SUM(months_active)                             AS customer_months,
       ROUND(1.0 * SUM(churned) / SUM(months_active), 4) AS monthly_churn
FROM long
GROUP BY dimension, segment
ORDER BY dimension, monthly_churn DESC;
