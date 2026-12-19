# Data Warehouse Migration & Star Schema Redesign

Audits a legacy reporting schema (wide, denormalized tables with text dates and
prices) and rebuilds it as a tested star schema: one sales fact and three
conformed dimensions. The transformation layer is written dbt-style (SQL models
that reference each other with `{{ ref() }}`), with a small Python runner so the
whole thing runs on SQLite with no extra installs.

**My role:** Data Engineer / Analytics Engineer

## What it does

1. **Audit** the legacy tables: row counts, null rates, distinct values, duplicate
   business keys, mixed date formats → [`docs/legacy_audit.md`](docs/legacy_audit.md)
2. **Stage** each source table once: parse `DD/MM/YYYY` and ISO dates, strip `$`
   and thousands separators from prices, standardize status, de-duplicate customers
3. **Model** a star schema: `dim_customer`, `dim_product`, `dim_date`, `fact_sales`
   at order-line grain, with surrogate keys and `-1` unknown members
4. **Test** it: unique, not-null, relationships, accepted values, and a revenue
   reconciliation back to the raw legacy rows (25 checks)

Design and decisions: [`docs/star_schema.md`](docs/star_schema.md)

```mermaid
flowchart LR
    legacy_orders --> stg_orders
    legacy_customers --> stg_customers
    legacy_products --> stg_products
    stg_orders --> dim_date
    stg_customers --> dim_customer
    stg_products --> dim_product
    stg_orders --> fact_sales
    dim_customer --> fact_sales
    dim_product --> fact_sales
```

## Run it

Python 3.9+ only, no packages needed (pytest for the tests).

```bash
python -m dwm all            # seed legacy data, build every model, run the data tests
python -m dwm audit --write  # regenerate docs/legacy_audit.md
python -m dwm lineage        # print the model DAG as Mermaid
python -m pytest -q          # unit tests
```

Then query `warehouse.db`; see [`analysis/example_queries.sql`](analysis/example_queries.sql)
for monthly revenue, category discounts, cancellation rates and top customers.

## Layout

```
legacy/schema.sql          legacy table definitions
dwm/seed.py                synthetic legacy data with the real data's problems
dwm/audit.py               legacy profiling
dwm/runner.py              ref() resolution, build order, materialization, lineage
dwm/checks.py              data tests and revenue reconciliation
models/staging/*.sql       one model per source table
models/marts/*.sql         dimensions and fact
models/tests.json          test configuration
tests/                     pytest suite
```

## Results on the sample data

| | Legacy | Star schema |
|---|---|---|
| Order lines | 3,781 | 3,781 (`fact_sales`) |
| Customer rows | 131 (11 duplicate codes) | 120 + unknown member |
| Date formats | 2 (ISO and `DD/MM/YYYY`) | 1, plus a 1,001-day `dim_date` |
| Net revenue | matches to within per-line rounding | ✔ reconciled |

## Next steps

- Type 2 slowly changing customer dimension, to keep city/segment history
- Incremental loads for `fact_sales`
- Port the models to dbt with the `dbt-duckdb` adapter
