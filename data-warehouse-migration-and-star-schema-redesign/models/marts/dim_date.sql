-- Calendar dimension covering every day between the first and last order.
-- date_key is an integer YYYYMMDD so the fact table can store a compact key.
WITH RECURSIVE bounds AS (
    SELECT MIN(order_date) AS first_day, MAX(order_date) AS last_day
    FROM {{ ref('stg_orders') }}
),
days(d) AS (
    SELECT first_day FROM bounds
    UNION ALL
    SELECT date(d, '+1 day') FROM days, bounds WHERE d < last_day
)
SELECT
    CAST(strftime('%Y%m%d', d) AS INTEGER)              AS date_key,
    d                                                   AS full_date,
    CAST(strftime('%Y', d) AS INTEGER)                  AS year,
    (CAST(strftime('%m', d) AS INTEGER) + 2) / 3        AS quarter,
    CAST(strftime('%m', d) AS INTEGER)                  AS month,
    CAST(strftime('%d', d) AS INTEGER)                  AS day_of_month,
    CASE CAST(strftime('%w', d) AS INTEGER)
        WHEN 0 THEN 'Sun' WHEN 1 THEN 'Mon' WHEN 2 THEN 'Tue' WHEN 3 THEN 'Wed'
        WHEN 4 THEN 'Thu' WHEN 5 THEN 'Fri' ELSE 'Sat' END AS day_name,
    CASE WHEN strftime('%w', d) IN ('0', '6') THEN 1 ELSE 0 END AS is_weekend
FROM days
