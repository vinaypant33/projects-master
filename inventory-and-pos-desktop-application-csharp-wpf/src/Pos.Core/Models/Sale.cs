namespace Pos.Core.Models;

public enum PaymentMethod
{
    Cash,
    Card,
    Upi,
}

public sealed record Payment(PaymentMethod Method, decimal Amount);

/// <summary>One line of a completed sale with every amount already worked out.</summary>
public sealed record SaleLine
{
    public required string Sku { get; init; }
    public required string Name { get; init; }
    public string Category { get; init; } = "";
    public int Quantity { get; init; }
    public decimal UnitPrice { get; init; }
    public decimal TaxRate { get; init; }

    /// <summary>Line and share of basket discount, before tax.</summary>
    public decimal Discount { get; init; }

    public decimal TaxableValue { get; init; }
    public decimal Tax { get; init; }
    public decimal Total => TaxableValue + Tax;

    /// <summary>Average cost per unit when it was sold, for margin reporting.</summary>
    public decimal UnitCost { get; init; }
}

public enum SaleKind
{
    Sale,
    Return,
}

public sealed record Sale
{
    public required string ReceiptNo { get; init; }
    public DateTime Timestamp { get; init; }
    public SaleKind Kind { get; init; } = SaleKind.Sale;

    /// <summary>For a return, the receipt it refunds.</summary>
    public string? OriginalReceiptNo { get; init; }

    public string Cashier { get; init; } = "";
    public string Note { get; init; } = "";
    public IReadOnlyList<SaleLine> Lines { get; init; } = Array.Empty<SaleLine>();
    public IReadOnlyList<Payment> Payments { get; init; } = Array.Empty<Payment>();

    /// <summary>Rounding to the nearest rupee, shown as "Round off" on the receipt.</summary>
    public decimal RoundOff { get; init; }

    public decimal Subtotal => Lines.Sum(l => l.UnitPrice * l.Quantity);
    public decimal Discount => Lines.Sum(l => l.Discount);
    public decimal TaxableValue => Lines.Sum(l => l.TaxableValue);
    public decimal Tax => Lines.Sum(l => l.Tax);
    public decimal Total => TaxableValue + Tax + RoundOff;
    public decimal Paid => Payments.Sum(p => p.Amount);
    public decimal Change => Math.Max(0, Paid - Total);
}
