using Pos.Core.Data;
using Pos.Core.Inventory;
using Pos.Core.Models;
using Pos.Core.Sales;
using Pos.Core.Seed;

namespace Pos.Core.Simulation;

public sealed record SimulationResult(int Days, int Receipts, int Returns, int LostLines, int PurchaseOrders, decimal NetSales);

/// <summary>
/// Drives the real checkout, return and reorder code with synthetic customers so
/// the reports have months of realistic history. Seeded, so runs are repeatable.
/// </summary>
public sealed class StoreSimulator
{
    private readonly InMemoryStore _store;
    private readonly Random _rng;
    private DateTime _now;

    public StoreSimulator(InMemoryStore store, int seed = 11)
    {
        _store = store;
        _rng = new Random(seed);
    }

    public SimulationResult Run(DateOnly start, int days, int catalogueSeed = 7)
    {
        var catalogue = new Catalogue(catalogueSeed);
        _now = start.ToDateTime(new TimeOnly(7, 0));
        var inventory = new InventoryService(_store, _store, () => _now);
        var checkout = new CheckoutService(_store, _store, inventory, () => _now);
        var returns = new ReturnService(_store, _store, () => _now);
        var planner = new ReorderPlanner(_store, _store, inventory);

        if (_store.All().Count == 0)
        {
            var products = catalogue.Products();
            foreach (var p in products) _store.Save(p);
            _store.Append(catalogue.OpeningStock(products, _now));
        }

        var products2 = _store.All().Where(p => p.IsActive).ToList();
        // a few products sell far more than the rest
        var weights = products2.Select(_ => Math.Pow(_rng.NextDouble(), 3) + 0.02).ToArray();
        var pending = new List<(DateOnly Due, string Sku, int Qty)>();
        int receipts = 0, rets = 0, lost = 0, orders = 0;
        decimal net = 0;
        var recent = new List<string>();

        for (var d = 0; d < days; d++)
        {
            var day = start.AddDays(d);
            _now = day.ToDateTime(new TimeOnly(7, 30));

            // deliveries due today, then place new orders
            foreach (var po in pending.Where(p => p.Due <= day).ToList())
            {
                var product = _store.BySku(po.Sku)!;
                inventory.Receive(po.Sku, po.Qty, catalogue.CostFor(product), $"PO-{day:yyyyMMdd}");
                pending.Remove(po);
            }
            foreach (var s in planner.Suggestions(_now))
            {
                if (pending.Any(p => p.Sku == s.Product.Sku)) continue;
                pending.Add((day.AddDays(planner.LeadTimeDays), s.Product.Sku, s.SuggestedQuantity));
                orders++;
            }

            var weekend = day.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday;
            var customers = _rng.Next(weekend ? 90 : 55, weekend ? 130 : 95);
            var times = Enumerable.Range(0, customers)
                .Select(_ => day.ToDateTime(new TimeOnly(8, 0)).AddMinutes(BusyMinute()))
                .OrderBy(t => t).ToList();

            foreach (var t in times)
            {
                _now = t;
                if (recent.Count > 0 && _rng.NextDouble() < 0.015)
                {
                    var receipt = recent[_rng.Next(recent.Count)];
                    var returnable = returns.Returnable(receipt).Where(kv => kv.Value > 0).ToList();
                    if (returnable.Count > 0)
                    {
                        var (sku, _) = returnable[_rng.Next(returnable.Count)];
                        var r = returns.Return(receipt, new Dictionary<string, int> { [sku] = 1 },
                            PaymentMethod.Cash, restock: _rng.NextDouble() < 0.7, reason: "customer return");
                        net += r.Total;
                        rets++;
                        continue;
                    }
                }

                var cart = new Cart();
                var lines = 1 + (int)Math.Floor(_rng.NextDouble() * _rng.NextDouble() * 7);
                for (var i = 0; i < lines; i++)
                {
                    var p = products2[Pick(weights)];
                    var qty = _rng.NextDouble() < 0.8 ? 1 : _rng.Next(2, 4);
                    var inCart = cart.Lines.FirstOrDefault(l => l.Product.Sku == p.Sku)?.Quantity ?? 0;
                    if (inventory.OnHand(p.Sku) < inCart + qty)
                    {
                        lost++;
                        continue;
                    }
                    cart.Add(p, qty);
                }
                if (cart.IsEmpty) continue;
                if (_rng.NextDouble() < 0.08) cart.SetBasketDiscountPercent(5);

                var sale = checkout.Checkout(cart, Pay(cart.Totals().Total));
                net += sale.Total;
                receipts++;
                recent.Add(sale.ReceiptNo);
                if (recent.Count > 300) recent.RemoveAt(0);
            }
        }
        return new SimulationResult(days, receipts, rets, lost, orders, net);
    }

    // morning and evening peaks over a 08:00-22:00 day
    private double BusyMinute()
    {
        var peak = _rng.NextDouble() < 0.5 ? 2.5 * 60 : 11 * 60;
        var m = peak + Normal() * 110;
        return Math.Clamp(m, 0, 14 * 60 - 1);
    }

    private IReadOnlyCollection<Payment> Pay(decimal total)
    {
        var r = _rng.NextDouble();
        if (r < 0.45) return new[] { new Payment(PaymentMethod.Upi, total) };
        if (r < 0.65) return new[] { new Payment(PaymentMethod.Card, total) };
        // cash: customers hand over a round note amount
        var note = total <= 100 ? 100m : total <= 500 ? Math.Ceiling(total / 100) * 100 : Math.Ceiling(total / 500) * 500;
        return new[] { new Payment(PaymentMethod.Cash, _rng.NextDouble() < 0.4 ? total : note) };
    }

    private int Pick(double[] weights)
    {
        var x = _rng.NextDouble() * weights.Sum();
        for (var i = 0; i < weights.Length; i++)
        {
            x -= weights[i];
            if (x <= 0) return i;
        }
        return weights.Length - 1;
    }

    private double Normal() =>
        Math.Sqrt(-2 * Math.Log(1 - _rng.NextDouble())) * Math.Cos(2 * Math.PI * _rng.NextDouble());
}
