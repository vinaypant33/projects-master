using Pos.Core.Models;

namespace Pos.Core.Sales;

public sealed class CartLine
{
    internal CartLine(Product product, int quantity)
    {
        Product = product;
        Quantity = quantity;
    }

    public Product Product { get; }
    public int Quantity { get; internal set; }

    /// <summary>Line discount in percent, 0-100.</summary>
    public decimal DiscountPercent { get; internal set; }

    public decimal Gross => Product.Price * Quantity;
    public decimal LineDiscount => Money.Round(Gross * DiscountPercent / 100m);
}

/// <summary>A priced line: discounts allocated, GST worked out.</summary>
public sealed record PricedLine(
    Product Product, int Quantity, decimal Gross, decimal LineDiscount, decimal BasketDiscount,
    decimal TaxableValue, decimal Tax)
{
    public decimal Discount => LineDiscount + BasketDiscount;
    public decimal Total => TaxableValue + Tax;
}

public sealed record CartTotals(IReadOnlyList<PricedLine> Lines, decimal RoundOff)
{
    public decimal Subtotal => Lines.Sum(l => l.Gross);
    public decimal Discount => Lines.Sum(l => l.Discount);
    public decimal TaxableValue => Lines.Sum(l => l.TaxableValue);
    public decimal Tax => Lines.Sum(l => l.Tax);
    public decimal Total => TaxableValue + Tax + RoundOff;
    public int Items => Lines.Sum(l => l.Quantity);
}

/// <summary>
/// The basket at the till. Prices are before GST; a basket discount is spread
/// over the lines in proportion to their value so each line's GST is charged on
/// what the customer actually pays. The grand total is rounded to the rupee.
/// </summary>
public sealed class Cart
{
    private readonly List<CartLine> _lines = new();
    private decimal _basketDiscount;
    private bool _basketIsPercent;

    public IReadOnlyList<CartLine> Lines => _lines;
    public bool IsEmpty => _lines.Count == 0;

    public CartLine Add(Product product, int quantity = 1)
    {
        if (quantity <= 0) throw new ArgumentOutOfRangeException(nameof(quantity));
        if (!product.IsActive) throw new InvalidOperationException($"{product.Name} is not for sale.");
        var line = _lines.FirstOrDefault(l => l.Product.Sku == product.Sku);
        if (line is null) _lines.Add(line = new CartLine(product, quantity));
        else line.Quantity += quantity;
        return line;
    }

    public void SetQuantity(string sku, int quantity)
    {
        var line = Find(sku);
        if (quantity < 0) throw new ArgumentOutOfRangeException(nameof(quantity));
        if (quantity == 0) _lines.Remove(line);
        else line.Quantity = quantity;
    }

    public void Remove(string sku) => _lines.Remove(Find(sku));

    public void SetLineDiscount(string sku, decimal percent)
    {
        if (percent is < 0 or > 100) throw new ArgumentOutOfRangeException(nameof(percent), "Discount must be 0-100%.");
        Find(sku).DiscountPercent = percent;
    }

    public void SetBasketDiscount(decimal amount) => (_basketDiscount, _basketIsPercent) = (Check(amount), false);

    public void SetBasketDiscountPercent(decimal percent)
    {
        if (percent > 100) throw new ArgumentOutOfRangeException(nameof(percent));
        (_basketDiscount, _basketIsPercent) = (Check(percent), true);
    }

    public void Clear()
    {
        _lines.Clear();
        _basketDiscount = 0;
        _basketIsPercent = false;
    }

    public CartTotals Totals()
    {
        var afterLine = _lines.Select(l => l.Gross - l.LineDiscount).ToList();
        var pool = afterLine.Sum();
        var basket = _basketIsPercent ? Money.Round(pool * _basketDiscount / 100m) : _basketDiscount;
        basket = Math.Min(basket, pool);
        var shares = Money.Allocate(basket, afterLine);

        var priced = _lines.Select((l, i) =>
        {
            var taxable = afterLine[i] - shares[i];
            return new PricedLine(l.Product, l.Quantity, l.Gross, l.LineDiscount, shares[i],
                taxable, Money.Round(taxable * l.Product.TaxRate));
        }).ToList();

        var exact = priced.Sum(p => p.Total);
        var roundOff = Math.Round(exact, 0, MidpointRounding.AwayFromZero) - exact;
        return new CartTotals(priced, roundOff);
    }

    private CartLine Find(string sku) =>
        _lines.FirstOrDefault(l => l.Product.Sku.Equals(sku, StringComparison.OrdinalIgnoreCase))
        ?? throw new KeyNotFoundException($"{sku} is not in the cart.");

    private static decimal Check(decimal value) =>
        value >= 0 ? value : throw new ArgumentOutOfRangeException(nameof(value), "Discount cannot be negative.");
}
