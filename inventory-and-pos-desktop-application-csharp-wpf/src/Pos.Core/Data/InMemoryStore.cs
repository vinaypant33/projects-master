using Pos.Core.Models;

namespace Pos.Core.Data;

/// <summary>All three repositories in memory. The file store builds on this.</summary>
public class InMemoryStore : IProductRepository, IStockLedger, ISalesRepository
{
    protected readonly Dictionary<string, Product> Products = new(StringComparer.OrdinalIgnoreCase);
    protected readonly Dictionary<string, List<StockMovement>> Movements = new(StringComparer.OrdinalIgnoreCase);
    protected readonly List<Sale> Sales = new();
    private readonly Dictionary<string, Sale> _byReceipt = new(StringComparer.OrdinalIgnoreCase);

    public IReadOnlyList<Product> All() => Products.Values.OrderBy(p => p.Sku).ToList();

    public Product? BySku(string sku) => Products.GetValueOrDefault(sku);

    public Product? ByBarcode(string barcode) => Products.Values.FirstOrDefault(p => p.Barcode == barcode);

    public virtual void Save(Product product)
    {
        if (string.IsNullOrWhiteSpace(product.Sku)) throw new ArgumentException("SKU is required.");
        var clash = ByBarcode(product.Barcode);
        if (product.Barcode.Length > 0 && clash is not null && !clash.Sku.Equals(product.Sku, StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException($"Barcode {product.Barcode} already belongs to {clash.Sku}.");
        Products[product.Sku] = product;
    }

    public virtual void Append(IEnumerable<StockMovement> movements)
    {
        foreach (var m in movements)
        {
            if (!Movements.TryGetValue(m.Sku, out var list)) Movements[m.Sku] = list = new();
            list.Add(m);
        }
    }

    public IReadOnlyList<StockMovement> ForSku(string sku) =>
        Movements.TryGetValue(sku, out var list) ? list : Array.Empty<StockMovement>();

    IReadOnlyList<StockMovement> IStockLedger.All() =>
        Movements.Values.SelectMany(l => l).OrderBy(m => m.Timestamp).ToList();

    public virtual void Add(Sale sale)
    {
        if (!_byReceipt.TryAdd(sale.ReceiptNo, sale))
            throw new InvalidOperationException($"Receipt {sale.ReceiptNo} already exists.");
        Sales.Add(sale);
    }

    public Sale? ByReceipt(string receiptNo) => _byReceipt.GetValueOrDefault(receiptNo);

    public IReadOnlyList<Sale> Between(DateTime from, DateTime toExclusive) =>
        Sales.Where(s => s.Timestamp >= from && s.Timestamp < toExclusive).OrderBy(s => s.Timestamp).ToList();

    public IReadOnlyList<Sale> ReturnsFor(string receiptNo) =>
        Sales.Where(s => s.Kind == SaleKind.Return && s.OriginalReceiptNo == receiptNo).ToList();

    public int LastSequence(DateOnly day)
    {
        var prefix = ReceiptNumbers.Prefix(day);
        return Sales.Where(s => s.ReceiptNo.StartsWith(prefix, StringComparison.Ordinal))
            .Select(s => ReceiptNumbers.Sequence(s.ReceiptNo))
            .DefaultIfEmpty(0).Max();
    }
}

/// <summary>Receipt numbers look like R20250714-0042 (day, then a daily sequence).</summary>
public static class ReceiptNumbers
{
    public static string Prefix(DateOnly day) => $"R{day:yyyyMMdd}-";

    public static string Format(DateOnly day, int sequence) => $"{Prefix(day)}{sequence:D4}";

    public static int Sequence(string receiptNo) =>
        int.TryParse(receiptNo.AsSpan(receiptNo.LastIndexOf('-') + 1), out var n) ? n : 0;
}
