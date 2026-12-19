-- Cancellation reasons by plan, with each reason's share of the plan's cancellations.
SELECT c.plan,
       x.reason,
       COUNT(*) AS cancellations,
       ROUND(1.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY c.plan), 4) AS share
FROM cancellations x
JOIN customers c ON c.customer_id = x.customer_id
GROUP BY c.plan, x.reason
ORDER BY c.plan, cancellations DESC;
