# Inventory & POS Desktop Application (C#/WPF)

A Windows point-of-sale and stock application for a small shop: scan or search
products into a basket, apply discounts, charge GST, take cash/card/UPI, print a
receipt, refund against a receipt, and keep stock and its cost up to date from
every sale, delivery, count and write-off. Reports cover daily sales, margin,
categories, top products, GST and payments, plus reorder suggestions.

**My role:** Software Developer

## What it does

- **Stock as a ledger.** Every change is a stock movement (purchase, sale,
  return, adjustment, write-off). Stock on hand is the sum; cost is a perpetual
  weighted average that only purchases change. A physical count posts the
  difference rather than overwriting the number.
- **Till.** Prices are before GST. Line discounts in %, a basket discount
  spread over the lines in proportion to value (to the paisa, largest-remainder)
  so GST is charged on what the customer pays, rupee round-off, split payments,
  change only from cash, no selling below zero stock, daily receipt numbers
  (`R20250714-0042`).
- **Returns.** Refund some or all units of an earlier receipt. Partial refunds
  are worked out from cumulative shares, so 1 + 2 units refund exactly what
  3 units cost; units can't be refunded twice; damaged returns can skip
  restocking. Credit notes print like receipts.
- **Reorder planner.** Reorder point = max(fixed level, sales per day over the
  last 28 days x (3-day lead time + 2 safety days)); order enough for lead time
  plus 14 days, never less than the usual lot.
- **Receipts.** 40-column thermal layout with the CGST/SGST split per rate.
- **WPF app (MVVM).** Point of sale tab (scan box that takes barcode-scanner
  input + Enter, search list, basket grid, payment, refund, last receipt),
  Products & stock tab (catalogue editor with EAN-13 validation, receive, set
  count, write off, low-stock highlighting) and Reports tab.

## Run it

Needs the .NET 10 SDK; the WPF app needs Windows.

```bash
dotnet build InventoryPos.sln
dotnet test InventoryPos.sln

# desktop app; data in %LOCALAPPDATA%\InventoryPos\store (or pass a folder)
# first start trades a synthetic month so the reports have data
dotnet run --project src/Pos.Wpf

# console runner over the same store
dotnet run --project src/Pos.Cli -- simulate --data out/store --days 90 --start 2025-07-01
dotnet run --project src/Pos.Cli -- report   --data out/store --from 2025-07-01 --to 2025-09-28
dotnet run --project src/Pos.Cli -- stock    --data out/store --low
dotnet run --project src/Pos.Cli -- reorder  --data out/store
dotnet run --project src/Pos.Cli -- receipt  --data out/store --no R20250705-0012
```

The simulator is not a separate model: it pushes synthetic customers through
the real `Cart`, `CheckoutService`, `ReturnService` and `ReorderPlanner`, with
deliveries arriving after the lead time.

Tests use xUnit. This machine had no network access, so the packages were
restored from the local NuGet cache (`dotnet restore --source
%USERPROFILE%\.nuget\packages`); elsewhere `dotnet test` gets them from nuget.org.

## Storage

The project plan called for a local SQL Server database. SQL
Server was not available here, so:

| Implementation | Used by | Status |
|---|---|---|
| `InMemoryStore` | tests | tested |
| `JournalStore`: `products.json` plus append-only `movements.jsonl` and `sales.jsonl` | WPF app, console | tested (round trip, torn last line, two stores open at once) |
| `SqlServerStore` + [`sql/schema.sql`](sql/schema.sql) | nothing yet | **untested**: ADO.NET base classes, needs a `SqlConnection` factory from Microsoft.Data.SqlClient |

## Layout

```
src/Pos.Core/                 class library, no package references
  Models/                     Product, StockMovement, Sale, Ean13
  Inventory/                  InventoryService (on hand, average cost), ReorderPlanner
  Sales/                      Cart, CheckoutService, ReturnService, ReceiptPrinter
  Reports/SalesReports.cs     daily, category, top products, GST, payments, hourly
  Data/                       repository interfaces, in-memory, JSON-lines journal, SQL Server (untested)
  Seed/Catalogue.cs           56 synthetic products in 7 categories, opening stock
  Simulation/StoreSimulator.cs  seeded customers trading through the real till
src/Pos.Cli/                  console runner
src/Pos.Wpf/                  WPF app: Mvvm/, ViewModels/, Views/, Services/
tests/Pos.Core.Tests/         xUnit tests
.github/workflows/ci.yml      build, test, simulate a month on windows-latest
```

## Results on the sample data

`pos simulate --days 90 --start 2025-07-01` (catalogue seed 7, simulator seed 11),
then `pos report` over the same 90 days:

| | 90 days |
|---|---|
| Receipts / returns | 6,939 / 125 |
| Items sold (net of returns) | 19,964 |
| Net sales incl. GST | 4,486,135.00 |
| Taxable value / GST | 4,020,228.25 / 465,754.23 |
| Gross margin | 1,093,783.84 (27.2%) |
| Average basket | 646.51 |
| Payments | UPI 2,026,342 / cash 1,535,088 / card 924,705 |
| Purchase orders raised by the planner | 266 |
| Basket lines lost to stock-outs | 1,275 |
| Closing stock value at average cost | 343,554.26 |

Of the 1,275 lost lines, 1,198 happen in the first 30 days (a 30-day run gives
that figure): the opening stock is thin and the planner has no sales history
yet. Once it has a few weeks of history, stock-outs nearly stop.

Running the simulator also showed a real performance problem: the journal
store reopened its files for every sale, and a 90-day run took 17.8 s. Keeping
the journals open brought it to 6.9 s (Debug build, same machine). The same
run on the in-memory store takes 1.3 s.

31 xUnit tests pass: average cost, counts and write-offs, EAN-13, GST and
discount allocation, checkout rules, exact partial refunds, reports, reorder
maths, receipt layout and journal replay.

Checked by hand rather than by tests: the WPF app starts, runs its first-start
simulation, shows the stock grid with low-stock rows highlighted, and a sale
driven through the till screen with UI Automation (scan four items, take
payment) produced the receipt shown on screen. There are no automated UI tests.

## Next steps

- Purchase orders and suppliers as first-class records instead of planner output
- Batch and expiry tracking for dairy and staples
- Barcode label printing and a customer-facing display
- Run `SqlServerStore` against a real instance and add integration tests
