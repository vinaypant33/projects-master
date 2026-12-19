-- Product dimension. product_sk = -1 is the "unknown" member.
SELECT
    ROW_NUMBER() OVER (ORDER BY sku) AS product_sk,
    sku,
    product_name,
    category,
    list_price,
    is_active
FROM {{ ref('stg_products') }}

UNION ALL

SELECT -1, 'UNKNOWN', 'Unknown product', 'Unknown', NULL, 0
