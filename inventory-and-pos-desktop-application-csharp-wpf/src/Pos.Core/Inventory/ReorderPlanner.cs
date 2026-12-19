using Pos.Core.Data;
using Pos.Core.Models;

namespace Pos.Core.Inventory;

public sealed record ReorderSuggestion(
    Product Product, int OnHand, decimal DailyUnits, decimal? DaysOfCover, int ReorderPoint, int SuggestedQuantity,
    decimal EstimatedCost);

/// <summary>
/// Flags items to reorder from recent sales speed rather than a fixed level alone:
/// reorder point = max(configured level, units sold during the supplier lead time + safety days),
/// order enough to cover lead time plus <see cref="CoverDays"/>, never less than the product's usual lot.
/// </summary>
public sealed class ReorderPlanner
{
    private readonly IProductRepository _products;
    private readonly IStockLedger _ledger;
    private readonly InventoryService _inventory;

    public ReorderPlanner(IProductRepository products, IStockLedger ledger, InventoryService inventory)
    {
        _products = products;
        _ledger = ledger;
        _inventory = inventory;
    }

    public int LookbackDays { get; init; } = 28;
    public int LeadTimeDays { get; init; } = 3;
    public int SafetyDays { get; init; } = 2;
    public int CoverDays { get; init; } = 14;

    /// <summary>Average units sold per day over the lookback window ending at <paramref name="asOf"/>.</summary>
    public decimal DailyUnits(string sku, DateTime asOf)
    {
        var from = asOf.AddDays(-LookbackDays);
        var sold = _ledger.ForSku(sku)
            .Where(m => m.Timestamp >= from && m.Timestamp < asOf
                        && m.Type is MovementType.Sale or MovementType.Return)
            .Sum(m => -m.Quantity);
        return Math.Max(0, (decimal)sold / LookbackDays);
    }

    public IReadOnlyList<ReorderSuggestion> Suggestions(DateTime asOf)
    {
        var list = new List<ReorderSuggestion>();
        foreach (var p in _products.All().Where(p => p.IsActive))
        {
            var onHand = _inventory.OnHand(p.Sku);
            var rate = DailyUnits(p.Sku, asOf);
            var point = Math.Max(p.ReorderLevel, (int)Math.Ceiling(rate * (LeadTimeDays + SafetyDays)));
            if (onHand > point) continue;

            var target = (int)Math.Ceiling(rate * (LeadTimeDays + CoverDays)) + point;
            var qty = Math.Max(p.ReorderQuantity, target - onHand);
            decimal? cover = rate > 0 ? Math.Round(Math.Max(0, onHand) / rate, 1) : null;
            list.Add(new ReorderSuggestion(p, onHand, Math.Round(rate, 2), cover, point, qty,
                Money.Round(qty * _inventory.AverageCost(p.Sku))));
        }
        return list.OrderBy(s => s.DaysOfCover ?? decimal.MaxValue).ThenBy(s => s.Product.Sku).ToList();
    }
}
