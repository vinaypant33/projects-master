-- One row per customer: the legacy table repeats a customer when they move,
-- so keep the most recent record.
SELECT customer_code, customer_name, email, city, segment, created AS created_date
FROM (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY customer_code ORDER BY created DESC) AS rn
    FROM legacy_customers
)
WHERE rn = 1
