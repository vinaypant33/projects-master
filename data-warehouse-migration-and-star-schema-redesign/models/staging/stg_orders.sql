-- One row per order line, with typed and standardized columns.
SELECT
    order_ref,
    order_line,
    CASE
        WHEN order_date LIKE '__/__/____'
            THEN substr(order_date, 7, 4) || '-' || substr(order_date, 4, 2) || '-' || substr(order_date, 1, 2)
        ELSE order_date
    END                                                              AS order_date,
    customer_code,
    sku,
    CAST(REPLACE(REPLACE(unit_price, '$', ''), ',', '') AS REAL)     AS unit_price,
    qty,
    COALESCE(discount_pct, 0) / 100.0                                AS discount_rate,
    CASE UPPER(TRIM(status))
        WHEN 'COMPLETE'  THEN 'COMPLETE'
        WHEN 'CANCELLED' THEN 'CANCELLED'
        WHEN 'RETURNED'  THEN 'RETURNED'
        ELSE 'UNKNOWN'
    END                                                              AS status
FROM legacy_orders
