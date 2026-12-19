-- Monthly active customers, new sign-ups, cancellations, churn rate and ARPU.
-- A customer counts as active in their cancellation month (they paid for it).
WITH act AS (
    SELECT month, COUNT(*) AS active, SUM(revenue) AS revenue, SUM(orders) AS orders
    FROM activity_monthly
    GROUP BY month
),
new AS (
    SELECT substr(signup_date, 1, 7) AS month, COUNT(*) AS n FROM customers GROUP BY 1
),
lost AS (
    SELECT substr(cancel_date, 1, 7) AS month, COUNT(*) AS n FROM cancellations GROUP BY 1
)
SELECT act.month,
       act.active,
       COALESCE(new.n, 0)                                   AS new_customers,
       COALESCE(lost.n, 0)                                  AS cancellations,
       ROUND(1.0 * COALESCE(lost.n, 0) / act.active, 4)     AS churn_rate,
       ROUND(act.revenue, 2)                                AS revenue,
       ROUND(act.revenue / act.active, 2)                   AS arpu
FROM act
LEFT JOIN new  ON new.month  = act.month
LEFT JOIN lost ON lost.month = act.month
ORDER BY act.month;
