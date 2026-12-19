-- Active customers per sign-up cohort and month of life (0 = sign-up month),
-- with the attributes the retention curves are split by.
SELECT substr(c.signup_date, 1, 7) AS cohort,
       (CAST(substr(a.month, 1, 4) AS INTEGER) * 12 + CAST(substr(a.month, 6, 2) AS INTEGER))
     - (CAST(substr(c.signup_date, 1, 4) AS INTEGER) * 12 + CAST(substr(c.signup_date, 6, 2) AS INTEGER))
                                   AS age,
       c.channel,
       c.plan,
       CASE c.signup_discount WHEN 1 THEN 'discount' ELSE 'full_price' END AS signup_offer,
       COUNT(*)                    AS active
FROM activity_monthly a
JOIN customers c ON c.customer_id = a.customer_id
GROUP BY 1, 2, 3, 4, 5;
