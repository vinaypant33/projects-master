using Pos.Core.Data;
using Pos.Core.Models;

namespace Pos.Core.Inventory;

public sealed record StockLevel(Product Product, int OnHand, decimal AverageCost)
{
    public decimal Value => OnHand > 0 ? OnHand * AverageCost : 0;
    public bool NeedsReorder => Product.IsActive && OnHand <= Product.ReorderLevel;
}

/// <summary>Stock on hand and weighted-average cost, both derived from the movement ledger.</summary>
public sealed class InventoryService
{
    private readonly IProductRepository _products;
    private readonly IStockLedger _ledger;
    private readonly Func<DateTime> _now;

    public InventoryService(IProductRepository products, IStockLedger ledger, Func<DateTime>? now = null)
    {
        _products = products;
        _ledger = ledger;
        _now = now ?? (() => DateTime.Now);
    }

    public int OnHand(string sku) => _ledger.ForSku(sku).Sum(m => m.Quantity);

    /// <summary>
    /// Perpetual weighted average: each purchase blends its cost with the
    /// units already on hand; sales and write-offs leave the average alone.
    /// </summary>
    public decimal AverageCost(string sku)
    {
        decimal avg = 0;
        var qty = 0;
        foreach (var m in _ledger.ForSku(sku))
        {
            if (m.Type == MovementType.Purchase && m.Quantity > 0)
            {
                avg = qty <= 0 ? m.UnitCost : (qty * avg + m.Quantity * m.UnitCost) / (qty + m.Quantity);
            }
            qty += m.Quantity;
        }
        return Math.Round(avg, 4);
    }

    public StockLevel Level(string sku)
    {
        var p = _products.BySku(sku) ?? throw new KeyNotFoundException($"Unknown SKU {sku}.");
        return new StockLevel(p, OnHand(sku), AverageCost(sku));
    }

    public IReadOnlyList<StockLevel> Levels() => _products.All().Select(p => Level(p.Sku)).ToList();

    public decimal TotalValue() => Levels().Sum(l => l.Value);

    public StockMovement Receive(string sku, int quantity, decimal unitCost, string reference = "")
    {
        Require(sku);
        if (quantity <= 0) throw new ArgumentOutOfRangeException(nameof(quantity), "Received quantity must be positive.");
        if (unitCost < 0) throw new ArgumentOutOfRangeException(nameof(unitCost), "Cost cannot be negative.");
        return Post(new StockMovement
        {
            Sku = sku, Quantity = quantity, Type = MovementType.Purchase, UnitCost = unitCost,
            Timestamp = _now(), Reference = reference,
        });
    }

    /// <summary>Records a physical count: posts the difference between counted and recorded stock.</summary>
    public StockMovement? Count(string sku, int counted, string reason = "stock count")
    {
        Require(sku);
        if (counted < 0) throw new ArgumentOutOfRangeException(nameof(counted));
        var diff = counted - OnHand(sku);
        if (diff == 0) return null;
        return Post(new StockMovement
        {
            Sku = sku, Quantity = diff, Type = MovementType.Adjustment, UnitCost = AverageCost(sku),
            Timestamp = _now(), Reference = reason,
        });
    }

    public StockMovement WriteOff(string sku, int quantity, string reason)
    {
        Require(sku);
        if (quantity <= 0) throw new ArgumentOutOfRangeException(nameof(quantity));
        if (quantity > OnHand(sku)) throw new InvalidOperationException($"Only {OnHand(sku)} of {sku} on hand.");
        return Post(new StockMovement
        {
            Sku = sku, Quantity = -quantity, Type = MovementType.WriteOff, UnitCost = AverageCost(sku),
            Timestamp = _now(), Reference = reason,
        });
    }

    private StockMovement Post(StockMovement m)
    {
        _ledger.Append(new[] { m });
        return m;
    }

    private void Require(string sku)
    {
        if (_products.BySku(sku) is null) throw new KeyNotFoundException($"Unknown SKU {sku}.");
    }
}
