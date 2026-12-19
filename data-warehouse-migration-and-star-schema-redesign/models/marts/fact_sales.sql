-- Grain: one row per order line.
-- order_ref / order_line are kept as a degenerate dimension.
SELECT
    o.order_ref,
    o.order_line,
    CAST(strftime('%Y%m%d', o.order_date) AS INTEGER)            AS date_key,
    COALESCE(c.customer_sk, -1)                                  AS customer_sk,
    COALESCE(p.product_sk, -1)                                   AS product_sk,
    o.status,
    o.qty                                                        AS quantity,
    o.unit_price,
    ROUND(o.unit_price * o.qty, 2)                               AS gross_amount,
    ROUND(o.unit_price * o.qty * o.discount_rate, 2)             AS discount_amount,
    ROUND(o.unit_price * o.qty * (1 - o.discount_rate), 2)       AS net_amount
FROM {{ ref('stg_orders') }} o
LEFT JOIN {{ ref('dim_customer') }} c ON c.customer_code = o.customer_code
LEFT JOIN {{ ref('dim_product') }}  p ON p.sku = o.sku
