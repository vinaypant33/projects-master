-- Warehouse tables the analysis reads. One row per customer, per customer-month
-- of activity, and per cancellation.
CREATE TABLE IF NOT EXISTS customers (
    customer_id     INTEGER PRIMARY KEY,
    signup_date     TEXT    NOT NULL,      -- ISO date
    channel         TEXT    NOT NULL,      -- acquisition channel
    plan            TEXT    NOT NULL,      -- basic | standard | premium
    region          TEXT    NOT NULL,
    signup_discount INTEGER NOT NULL,      -- 1 if acquired with a first-month discount
    monthly_fee     REAL    NOT NULL
);

CREATE TABLE IF NOT EXISTS activity_monthly (
    customer_id     INTEGER NOT NULL REFERENCES customers(customer_id),
    month           TEXT    NOT NULL,      -- YYYY-MM
    sessions        INTEGER NOT NULL,
    orders          INTEGER NOT NULL,
    revenue         REAL    NOT NULL,      -- fee plus add-on orders
    support_tickets INTEGER NOT NULL,
    used_discount   INTEGER NOT NULL,
    PRIMARY KEY (customer_id, month)
);

CREATE TABLE IF NOT EXISTS cancellations (
    customer_id     INTEGER PRIMARY KEY REFERENCES customers(customer_id),
    cancel_date     TEXT    NOT NULL,
    reason          TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_activity_month ON activity_monthly(month);
