-- Customer dimension. customer_sk = -1 is the "unknown" member, so fact rows
-- whose customer is missing from the master data still join.
SELECT
    ROW_NUMBER() OVER (ORDER BY customer_code) AS customer_sk,
    customer_code,
    customer_name,
    email,
    city,
    segment,
    created_date
FROM {{ ref('stg_customers') }}

UNION ALL

SELECT -1, 'UNKNOWN', 'Unknown customer', NULL, NULL, NULL, NULL
