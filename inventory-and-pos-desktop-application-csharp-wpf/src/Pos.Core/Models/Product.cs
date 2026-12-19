namespace Pos.Core.Models;

public sealed record Product
{
    public required string Sku { get; init; }
    public required string Name { get; init; }
    public string Category { get; init; } = "General";

    /// <summary>EAN-13 barcode printed on the pack; scanning it adds the product to the cart.</summary>
    public string Barcode { get; init; } = "";

    /// <summary>Selling price before GST.</summary>
    public decimal Price { get; init; }

    /// <summary>GST rate as a fraction: 0, 0.05, 0.12, 0.18 or 0.28.</summary>
    public decimal TaxRate { get; init; }

    /// <summary>When stock on hand falls to this level the product is flagged for reordering.</summary>
    public int ReorderLevel { get; init; }

    /// <summary>Default quantity to order when restocking.</summary>
    public int ReorderQuantity { get; init; }

    public bool IsActive { get; init; } = true;

    public override string ToString() => $"{Sku} {Name}";
}
