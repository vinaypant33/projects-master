namespace Pos.Core.Models;

public enum MovementType
{
    /// <summary>Goods received from a supplier (positive).</summary>
    Purchase,

    /// <summary>Sold at the till (negative).</summary>
    Sale,

    /// <summary>Customer return put back on the shelf (positive).</summary>
    Return,

    /// <summary>Stock count correction (either sign).</summary>
    Adjustment,

    /// <summary>Damaged or expired goods written off (negative).</summary>
    WriteOff,
}

/// <summary>
/// Every change to stock is a movement; stock on hand is the sum of movements.
/// Nothing ever edits a quantity in place, so the history explains the number.
/// </summary>
public sealed record StockMovement
{
    public required string Sku { get; init; }
    public int Quantity { get; init; }
    public MovementType Type { get; init; }
    public DateTime Timestamp { get; init; }

    /// <summary>Cost per unit for purchases; the average cost at the time for everything else.</summary>
    public decimal UnitCost { get; init; }

    /// <summary>Receipt number, supplier invoice or a note.</summary>
    public string Reference { get; init; } = "";
}
