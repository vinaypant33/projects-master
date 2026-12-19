using Pos.Core.Data;
using Pos.Core.Models;

namespace Pos.Core.Reports;

public sealed record DaySummary(
    DateOnly Day, int Receipts, int Returns, int Items, decimal Discount, decimal TaxableValue, decimal Tax,
    decimal NetSales, decimal Cost)
{
    public decimal GrossMargin => TaxableValue - Cost;
    public decimal MarginPercent => TaxableValue == 0 ? 0 : Math.Round(100 * GrossMargin / TaxableValue, 1);
    public decimal AverageBasket => Receipts == 0 ? 0 : Math.Round(NetSales / Receipts, 2);
}

public sealed record CategorySales(string Category, int Quantity, decimal TaxableValue, decimal Cost)
{
    public decimal GrossMargin => TaxableValue - Cost;
    public decimal MarginPercent => TaxableValue == 0 ? 0 : Math.Round(100 * GrossMargin / TaxableValue, 1);
}

public sealed record ProductSales(string Sku, string Name, int Quantity, decimal TaxableValue, decimal GrossMargin);

/// <summary>GST collected at one rate, split equally into central and state tax.</summary>
public sealed record GstLine(decimal Rate, decimal TaxableValue, decimal Cgst, decimal Sgst)
{
    public decimal Total => Cgst + Sgst;
}

public sealed record PaymentTotal(PaymentMethod Method, int Count, decimal Amount);

/// <summary>Read-only reports over recorded sales. Returns are included as negative amounts.</summary>
public sealed class SalesReports
{
    private readonly ISalesRepository _sales;

    public SalesReports(ISalesRepository sales) => _sales = sales;

    public IReadOnlyList<Sale> Range(DateOnly from, DateOnly to) =>
        _sales.Between(from.ToDateTime(TimeOnly.MinValue), to.AddDays(1).ToDateTime(TimeOnly.MinValue));

    public IReadOnlyList<DaySummary> Daily(DateOnly from, DateOnly to) =>
        Range(from, to)
            .GroupBy(s => DateOnly.FromDateTime(s.Timestamp))
            .OrderBy(g => g.Key)
            .Select(g => new DaySummary(
                g.Key,
                g.Count(s => s.Kind == SaleKind.Sale),
                g.Count(s => s.Kind == SaleKind.Return),
                g.SelectMany(s => s.Lines).Sum(l => l.Quantity),
                g.Sum(s => s.Discount),
                g.Sum(s => s.TaxableValue),
                g.Sum(s => s.Tax),
                g.Sum(s => s.Total),
                g.SelectMany(s => s.Lines).Sum(l => l.UnitCost * l.Quantity)))
            .ToList();

    public IReadOnlyList<CategorySales> ByCategory(DateOnly from, DateOnly to) =>
        Range(from, to).SelectMany(s => s.Lines)
            .GroupBy(l => l.Category)
            .Select(g => new CategorySales(g.Key, g.Sum(l => l.Quantity), g.Sum(l => l.TaxableValue),
                g.Sum(l => l.UnitCost * l.Quantity)))
            .OrderByDescending(c => c.TaxableValue)
            .ToList();

    public IReadOnlyList<ProductSales> TopProducts(DateOnly from, DateOnly to, int count = 10) =>
        Range(from, to).SelectMany(s => s.Lines)
            .GroupBy(l => (l.Sku, l.Name))
            .Select(g => new ProductSales(g.Key.Sku, g.Key.Name, g.Sum(l => l.Quantity), g.Sum(l => l.TaxableValue),
                g.Sum(l => l.TaxableValue - l.UnitCost * l.Quantity)))
            .OrderByDescending(p => p.TaxableValue)
            .Take(count)
            .ToList();

    public IReadOnlyList<GstLine> Gst(DateOnly from, DateOnly to) =>
        Range(from, to).SelectMany(s => s.Lines)
            .GroupBy(l => l.TaxRate)
            .OrderBy(g => g.Key)
            .Select(g =>
            {
                var tax = g.Sum(l => l.Tax);
                var cgst = Money.Round(tax / 2);
                return new GstLine(g.Key, g.Sum(l => l.TaxableValue), cgst, tax - cgst);
            })
            .ToList();

    public IReadOnlyList<PaymentTotal> ByPayment(DateOnly from, DateOnly to) =>
        Range(from, to).SelectMany(s => s.Payments.Select(p => (s, p)))
            .GroupBy(x => x.p.Method)
            .OrderBy(g => g.Key)
            .Select(g => new PaymentTotal(g.Key, g.Count(), g.Sum(x => PaymentNetOfChange(x.s, x.p))))
            .ToList();

    /// <summary>Net sales by hour of day, 0-23.</summary>
    public decimal[] Hourly(DateOnly from, DateOnly to)
    {
        var hours = new decimal[24];
        foreach (var s in Range(from, to)) hours[s.Timestamp.Hour] += s.Total;
        return hours;
    }

    // change is handed back in cash, so cash takings are cash tendered minus change
    private static decimal PaymentNetOfChange(Sale s, Payment p) =>
        p.Method == PaymentMethod.Cash ? p.Amount - s.Change : p.Amount;
}
