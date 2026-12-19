SELECT
    sku,
    product_name,
    category,
    CAST(REPLACE(REPLACE(list_price, '$', ''), ',', '') AS REAL) AS list_price,
    CASE WHEN active = 'N' THEN 0 ELSE 1 END                     AS is_active
FROM legacy_products
