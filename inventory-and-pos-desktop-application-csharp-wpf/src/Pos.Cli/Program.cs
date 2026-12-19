using System.Globalization;
using Pos.Core.Data;
using Pos.Core.Inventory;
using Pos.Core.Reports;
using Pos.Core.Sales;
using Pos.Core.Simulation;

const string Usage = """
    pos <command> [options]          (all commands take --data <folder>, default out/store)

      simulate  --days 90 --start 2025-07-01 [--seed 11]   run synthetic trading days through the real till
      report    --from 2025-07-01 --to 2025-07-31          sales, margin, categories, GST, payments
      stock     [--low]                                    stock levels and value
      reorder   [--asof 2025-09-28]                        reorder suggestions
      receipt   --no R20250714-0001                        print a receipt or credit note
    """;

var opts = ParseOptions(args.Skip(1).ToArray());
var dataDir = opts.GetValueOrDefault("data", Path.Combine("out", "store"));
var command = args.Length > 0 ? args[0] : "help";
var inv = CultureInfo.InvariantCulture;

try
{
    switch (command)
    {
        case "simulate":
        {
            using var store = new JournalStore(dataDir);
            var start = DateOnly.Parse(opts.GetValueOrDefault("start", "2025-07-01"), inv);
            var days = int.Parse(opts.GetValueOrDefault("days", "90"), inv);
            var result = new StoreSimulator(store, int.Parse(opts.GetValueOrDefault("seed", "11"), inv)).Run(start, days);
            Console.WriteLine($"Simulated {result.Days} days from {start:yyyy-MM-dd} into {dataDir}");
            Console.WriteLine($"  receipts {result.Receipts}, returns {result.Returns}, purchase orders {result.PurchaseOrders}");
            Console.WriteLine($"  lines lost to stock-outs {result.LostLines}, net sales {result.NetSales.ToString("N2", inv)}");
            break;
        }
        case "report":
        {
            var store = Open(dataDir);
            var from = DateOnly.Parse(opts["from"], inv);
            var to = DateOnly.Parse(opts["to"], inv);
            Report(new SalesReports(store), from, to);
            break;
        }
        case "stock":
        {
            var store = Open(dataDir);
            var levels = new InventoryService(store, store).Levels();
            Console.WriteLine($"{"SKU",-8} {"Product",-26} {"Category",-14} {"On hand",7} {"Avg cost",9} {"Value",11}");
            foreach (var l in levels.Where(l => !opts.ContainsKey("low") || l.NeedsReorder))
                Console.WriteLine($"{l.Product.Sku,-8} {l.Product.Name,-26} {l.Product.Category,-14} {l.OnHand,7} " +
                                  $"{l.AverageCost.ToString("0.00", inv),9} {l.Value.ToString("N2", inv),11}" +
                                  (l.NeedsReorder ? "  LOW" : ""));
            Console.WriteLine($"Stock value {levels.Sum(l => l.Value).ToString("N2", inv)}; " +
                              $"{levels.Count(l => l.NeedsReorder)} of {levels.Count} at or below reorder level");
            break;
        }
        case "reorder":
        {
            var store = Open(dataDir);
            var asOf = opts.TryGetValue("asof", out var a) ? DateTime.Parse(a, inv) : LastActivity(store);
            var inventory = new InventoryService(store, store);
            var list = new ReorderPlanner(store, store, inventory).Suggestions(asOf);
            Console.WriteLine($"Reorder suggestions as of {asOf:yyyy-MM-dd}");
            Console.WriteLine($"{"SKU",-8} {"Product",-26} {"On hand",7} {"Per day",8} {"Cover d",8} {"Point",6} {"Order",6} {"Est. cost",11}");
            foreach (var s in list)
                Console.WriteLine($"{s.Product.Sku,-8} {s.Product.Name,-26} {s.OnHand,7} {s.DailyUnits.ToString("0.00", inv),8} " +
                                  $"{(s.DaysOfCover?.ToString("0.0", inv) ?? "-"),8} {s.ReorderPoint,6} {s.SuggestedQuantity,6} " +
                                  $"{s.EstimatedCost.ToString("N2", inv),11}");
            Console.WriteLine($"{list.Count} items, estimated cost {list.Sum(s => s.EstimatedCost).ToString("N2", inv)}");
            break;
        }
        case "receipt":
        {
            var store = Open(dataDir);
            var sale = store.ByReceipt(opts["no"]) ?? throw new ArgumentException($"Receipt {opts["no"]} not found.");
            Console.Write(new ReceiptPrinter().Format(sale));
            break;
        }
        default:
            Console.WriteLine(Usage);
            break;
    }
    return 0;
}
catch (Exception ex) when (ex is ArgumentException or FormatException or KeyNotFoundException or InvalidOperationException)
{
    Console.Error.WriteLine($"error: {ex.Message}");
    return 2;
}

static JournalStore Open(string dir)
{
    if (!Directory.Exists(dir)) throw new ArgumentException($"{dir} not found; run 'pos simulate' first.");
    return new JournalStore(dir);
}

static DateTime LastActivity(JournalStore store) =>
    ((IStockLedger)store).All().Select(m => m.Timestamp).DefaultIfEmpty(DateTime.Now).Max().Date.AddDays(1);

static void Report(SalesReports r, DateOnly from, DateOnly to)
{
    var inv = CultureInfo.InvariantCulture;
    string N(decimal v) => v.ToString("N2", inv);
    var days = r.Daily(from, to);
    Console.WriteLine($"Sales {from:yyyy-MM-dd} to {to:yyyy-MM-dd}: {days.Count} trading days");
    Console.WriteLine($"  receipts {days.Sum(d => d.Receipts)}, returns {days.Sum(d => d.Returns)}, items {days.Sum(d => d.Items)}");
    var taxable = days.Sum(d => d.TaxableValue);
    var margin = days.Sum(d => d.GrossMargin);
    Console.WriteLine($"  net sales {N(days.Sum(d => d.NetSales))}  taxable {N(taxable)}  GST {N(days.Sum(d => d.Tax))}  discounts {N(days.Sum(d => d.Discount))}");
    Console.WriteLine($"  gross margin {N(margin)} ({(taxable == 0 ? 0 : 100 * margin / taxable).ToString("0.0", inv)}%)" +
                      $"  average basket {N(days.Sum(d => d.NetSales) / Math.Max(1, days.Sum(d => d.Receipts)))}");

    Console.WriteLine("\nBy category");
    foreach (var c in r.ByCategory(from, to))
        Console.WriteLine($"  {c.Category,-14} {c.Quantity,6} units {N(c.TaxableValue),13} margin {c.MarginPercent.ToString("0.0", inv),5}%");

    Console.WriteLine("\nTop products");
    foreach (var p in r.TopProducts(from, to, 5))
        Console.WriteLine($"  {p.Sku,-8} {p.Name,-26} {p.Quantity,6} units {N(p.TaxableValue),12}");

    Console.WriteLine("\nGST");
    foreach (var g in r.Gst(from, to))
        Console.WriteLine($"  {(g.Rate * 100).ToString("0", inv),3}%  taxable {N(g.TaxableValue),13}  CGST {N(g.Cgst),10}  SGST {N(g.Sgst),10}");

    Console.WriteLine("\nPayments");
    foreach (var p in r.ByPayment(from, to))
        Console.WriteLine($"  {p.Method,-5} {p.Count,6} {N(p.Amount),13}");

    var hours = r.Hourly(from, to);
    var busiest = Array.IndexOf(hours, hours.Max());
    Console.WriteLine($"\nBusiest hour {busiest:00}:00-{busiest + 1:00}:00 ({N(hours[busiest])})");
}

static Dictionary<string, string> ParseOptions(string[] a)
{
    var d = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
    for (var i = 0; i < a.Length; i++)
    {
        if (!a[i].StartsWith("--")) throw new ArgumentException($"Unexpected argument '{a[i]}'.");
        d[a[i][2..]] = i + 1 < a.Length && !a[i + 1].StartsWith("--") ? a[++i] : "true";
    }
    return d;
}
