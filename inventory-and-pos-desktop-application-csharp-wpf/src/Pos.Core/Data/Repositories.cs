using Pos.Core.Models;

namespace Pos.Core.Data;

public interface IProductRepository
{
    IReadOnlyList<Product> All();
    Product? BySku(string sku);
    Product? ByBarcode(string barcode);
    void Save(Product product);
}

/// <summary>Append-only list of stock movements.</summary>
public interface IStockLedger
{
    void Append(IEnumerable<StockMovement> movements);
    IReadOnlyList<StockMovement> ForSku(string sku);
    IReadOnlyList<StockMovement> All();
}

public interface ISalesRepository
{
    void Add(Sale sale);
    Sale? ByReceipt(string receiptNo);
    IReadOnlyList<Sale> Between(DateTime from, DateTime toExclusive);

    /// <summary>Returns already recorded against a receipt.</summary>
    IReadOnlyList<Sale> ReturnsFor(string receiptNo);

    /// <summary>Highest receipt sequence used so far for the given day (0 if none).</summary>
    int LastSequence(DateOnly day);
}
