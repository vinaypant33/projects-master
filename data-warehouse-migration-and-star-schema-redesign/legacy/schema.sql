-- Legacy reporting schema, as exported from the old reporting database.
-- One wide table per business area: no surrogate keys, text dates in mixed
-- formats, prices stored as text, and free-text status values.

CREATE TABLE IF NOT EXISTS legacy_orders (
    order_ref        TEXT,     -- e.g. 'SO-000123'
    order_line       INTEGER,
    order_date       TEXT,     -- 'YYYY-MM-DD' or 'DD/MM/YYYY'
    customer_code    TEXT,
    customer_name    TEXT,     -- copied onto every order line
    customer_city    TEXT,
    customer_segment TEXT,
    sku              TEXT,
    product_name     TEXT,
    category         TEXT,
    unit_price       TEXT,     -- e.g. '1,299.00' or '$45.50'
    qty              INTEGER,
    discount_pct     REAL,     -- 0-100, NULL means no discount
    status           TEXT      -- 'COMPLETE', 'complete', 'Cancelled', 'RETURNED', ...
);

CREATE TABLE IF NOT EXISTS legacy_customers (
    customer_code TEXT,
    customer_name TEXT,
    email         TEXT,
    city          TEXT,
    segment       TEXT,
    created       TEXT          -- same customer can appear more than once
);

CREATE TABLE IF NOT EXISTS legacy_products (
    sku          TEXT,
    product_name TEXT,
    category     TEXT,
    list_price   TEXT,
    active       TEXT           -- 'Y' / 'N' / NULL
);
