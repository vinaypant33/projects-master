# Star schema design

## Before: legacy reporting tables

`legacy_orders` is one wide table: every order line repeats the customer's name,
city and segment and the product's name and category. Dates come in two formats,
prices are text (some with `$` or thousands separators), and status is free text.
`legacy_customers` holds a new row each time a customer moves, so the customer
code is not unique. See [legacy_audit.md](legacy_audit.md) for the numbers.

## After: one fact, three dimensions

```mermaid
erDiagram
    fact_sales }o--|| dim_date : date_key
    fact_sales }o--|| dim_customer : customer_sk
    fact_sales }o--|| dim_product : product_sk

    fact_sales {
        text order_ref
        int order_line
        int date_key
        int customer_sk
        int product_sk
        text status
        int quantity
        real unit_price
        real gross_amount
        real discount_amount
        real net_amount
    }
    dim_customer {
        int customer_sk
        text customer_code
        text customer_name
        text city
        text segment
    }
    dim_product {
        int product_sk
        text sku
        text product_name
        text category
        real list_price
        int is_active
    }
    dim_date {
        int date_key
        text full_date
        int year
        int quarter
        int month
        text day_name
        int is_weekend
    }
```

## Decisions

| Decision | Why |
|---|---|
| Grain of `fact_sales` is one order line | It is the lowest level in the source, so every report can be rolled up from it. |
| Integer surrogate keys on dimensions | Smaller joins than text codes, and they isolate the warehouse from source key changes. |
| `-1` "unknown" member in each dimension | An order with a customer or SKU missing from master data still loads and still counts in totals. |
| `date_key` as `YYYYMMDD` integer | Readable, sorts correctly, and easy to filter without a join. |
| Status kept on the fact | Cancelled and returned lines stay in the warehouse; reports choose whether to include them. |
| Customers type 1 (latest record wins) | The business only reports on current city and segment. History can move to a type 2 dimension later. |

## Layers

1. **Staging** (`models/staging/`): one model per source table. Types, formats and
   duplicates are fixed here and nowhere else.
2. **Marts** (`models/marts/`): dimensions and the fact, built only from staging
   models through `{{ ref() }}`.
3. **Tests** (`models/tests.json`): uniqueness, not-null, relationships, accepted
   values, and a revenue reconciliation back to the raw legacy rows.
