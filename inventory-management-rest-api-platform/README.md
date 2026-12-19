# Inventory Management REST API Platform

A backend for inventory operations: products, warehouses, stock receipts,
adjustments and transfers, order reservations, reports and webhooks, behind a
versioned REST API with role-based access. Stock changes are transaction-safe:
two clients can never take the same last unit, and every change is a row in a
ledger that the stock levels can be reconciled against.

**My role:** Software Developer

Python and Flask with SQLite through the standard library (no ORM); the only
dependency is Flask.

## What it does

| Area | Details |
|---|---|
| Auth and roles | e-mail/password login, signed bearer tokens; roles `viewer` < `clerk` < `manager` < `admin` grant permissions such as `stock:transfer`; a disabled or demoted user loses access on the next request |
| Catalog | products and warehouses; search, filters, sorting, pagination with `next`/`prev` links; products are deactivated, never deleted |
| Stock | receipts, adjustments (with reason), transfers between warehouses; one ledger row per change; `GET /stock/reconciliation` proves levels = ledger |
| Orders | reserve stock for all lines of an order or none (every short line is reported), then fulfil (ships, writes the ledger) or cancel (releases) |
| Safety | `BEGIN IMMEDIATE` around every stock change, CHECK constraints (`on_hand >= 0`, `reserved <= on_hand`) as a second line, ETag/`If-Match` on product edits (412 on a stale version, 428 without one), `Idempotency-Key` on stock and order POSTs |
| Validation | every bad field reported at once (422), unknown fields rejected; errors are RFC 7807 `application/problem+json` |
| Integrations | webhooks for `stock.changed`, `stock.low`, `order.*`, written to an outbox in the same transaction as the change, HMAC-SHA256 signed, retried with backoff; CSV export of products and reports; OpenAPI 3 spec at `/openapi.json` generated from the routes and validation schemas |
| Operations | `X-Request-ID` on every response, audit log of every write request including rejected ones, low-stock and valuation reports |

```
inventory/
  app.py            application factory, blueprint registration
  db.py             per-request connection, BEGIN IMMEDIATE transactions
  schema.sql        tables, constraints, indexes
  auth.py           password hashing, tokens, roles -> permissions, @require
  validation.py     request schemas and field errors
  errors.py         problem+json errors
  idempotency.py    Idempotency-Key handling
  audit.py          request ids, audit log
  openapi.py        spec generator
  seed.py           demo data
  services/         catalog, stock, orders, events (outbox + webhooks), reports
  api/              thin blueprints: auth, catalog, stock, orders, webhooks, reports
scripts/loadtest.py real-HTTP load test with an oversell check
docs/openapi.json   generated spec (CI fails if it drifts)
tests/              32 tests
```

Services take a connection and plain values, so the same code runs from the
API, the CLI, the seed script and the tests.

## Run it

```bash
python -m inventory seed             # instance/inventory.db with demo data (users listed in inventory/seed.py)
python -m inventory run              # http://127.0.0.1:5000
python -m inventory dispatch --loop  # deliver webhooks
python -m inventory reconcile        # stock levels vs ledger
python -m pytest -q
python scripts/loadtest.py
```

```bash
TOKEN=$(curl -s -X POST localhost:5000/api/v1/auth/token -H 'Content-Type: application/json' \
  -d '{"email": "clerk@example.com", "password": "clerk-demo-pass"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
curl -s localhost:5000/api/v1/reports/low-stock -H "Authorization: Bearer $TOKEN"
curl -s -X POST localhost:5000/api/v1/orders/SO-1001/reservations -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: so-1001' \
  -d '{"lines": [{"product_id": 1, "warehouse_id": 1, "quantity": 2}]}'
```

The API has 27 paths and 33 operations; see `docs/openapi.json`.

## Results

Measured on a Windows laptop with the Flask/Werkzeug threaded development
server and SQLite in WAL mode:

* **No overselling.** 25 concurrent clients each reserving 1 of the last 10
  units: exactly 10 succeed, 15 get `409 insufficient_stock` (test). In the
  HTTP load test, 16 clients made 208 reservation attempts for 100 units of
  one product: 100 accepted, 108 rejected, 0 available left, 0 ledger
  mismatches (two runs, same result).
* **Throughput** (same load test, loopback HTTP): about 90-115 read requests/s
  (p50 130-150 ms, p95 240-320 ms under 16 parallel clients) and 70-90
  reservations/s, all writes serialized by the SQLite write lock. This is the
  development server with one SQLite file; it shows correctness under
  contention more than production capacity.
* **Seed data:** 120 products in 3 warehouses, 300 simulated orders: 205
  fulfilled, 12 cancelled, 26 open, 57 rejected for insufficient stock;
  ledger and levels agree.

One real bug was found by running the stock flows: decrements were written
as `INSERT ... ON CONFLICT DO UPDATE`, and SQLite evaluates the CHECK
constraint on the row the INSERT *would* create (`on_hand = -4`), so every
transfer out failed. Stock changes now update the existing row and only
insert for positive changes.

## Next steps

- PostgreSQL with `SELECT ... FOR UPDATE` row locks, so writes to different
  products no longer queue behind one database lock
- Run behind gunicorn/waitress and measure again
- Purchase orders with partial receipts, and lot/expiry tracking
- Store idempotency keys inside the same transaction as the operation, which
  closes the small window where two identical requests arrive at once
