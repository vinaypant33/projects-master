# Legacy schema audit

## legacy_customers

Rows: **131**

Duplicate business keys: **11**
Date formats: YYYY-MM-DD: 131

| column | null % | distinct | samples |
|---|---|---|---|
| customer_code | 0.0 | 120 | C00001, C00002, C00003 |
| customer_name | 0.0 | 120 | Customer 1, Customer 2, Customer 3 |
| email | 0.0 | 120 | c1@example.com, c2@example.com, c3@example.com |
| city | 0.0 | 7 | Chennai, Mumbai, Pune |
| segment | 0.0 | 3 | Retail, Enterprise, SMB |
| created | 0.0 | 122 | 2019-02-21, 2019-10-13, 2022-01-21 |

## legacy_orders

Rows: **3781**

Duplicate business keys: **0**
Date formats: DD/MM/YYYY: 1166, YYYY-MM-DD: 2615

| column | null % | distinct | samples |
|---|---|---|---|
| order_ref | 0.0 | 1500 | SO-000001, SO-000002, SO-000003 |
| order_line | 0.0 | 4 | 1, 2, 3 |
| order_date | 0.0 | 1325 | 30/12/2023, 2023-12-30, 2022-07-17 |
| customer_code | 0.0 | 120 | C00083, C00093, C00028 |
| customer_name | 0.0 | 120 | Customer 83, Customer 93, Customer 28 |
| customer_city | 0.0 | 7 | Hyderabad, Chennai, Pune |
| customer_segment | 0.0 | 3 | Enterprise, Retail, SMB |
| sku | 0.0 | 60 | SKU-0051, SKU-0016, SKU-0034 |
| product_name | 0.0 | 60 | Electronics item 51, Electronics item 16, Electronics item 34 |
| category | 0.0 | 4 | Electronics, Office, Home |
| unit_price | 0.0 | 170 | 19961.73, 35206.18, 29,209.53 |
| qty | 0.0 | 6 | 6, 5, 3 |
| discount_pct | 40.8 | 3 | 5.0, 10.0, 15.0 |
| status | 0.0 | 6 | CANCELLED, COMPLETE, complete |

## legacy_products

Rows: **60**

Duplicate business keys: **0**

| column | null % | distinct | samples |
|---|---|---|---|
| sku | 0.0 | 60 | SKU-0001, SKU-0002, SKU-0003 |
| product_name | 0.0 | 60 | Home item 1, Home item 2, Office item 3 |
| category | 0.0 | 4 | Home, Office, Electronics |
| list_price | 0.0 | 60 | 2,404.29, 3373.36, 1671.93 |
| active | 20.0 | 2 | Y, N |
