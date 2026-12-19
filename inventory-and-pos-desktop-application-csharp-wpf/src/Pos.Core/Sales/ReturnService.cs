using Pos.Core.Data;
using Pos.Core.Models;

namespace Pos.Core.Sales;

/// <summary>
/// Refunds items from an earlier receipt. The refund is the share of what the
/// customer actually paid for those units (after discounts, with GST), and the
/// same units can never be refunded twice.
/// </summary>
public sealed class ReturnService
{
    private readonly ISalesRepository _sales;
    private readonly IStockLedger _ledger;
    private readonly Func<DateTime> _now;

    public ReturnService(ISalesRepository sales, IStockLedger ledger, Func<DateTime>? now = null)
    {
        _sales = sales;
        _ledger = ledger;
        _now = now ?? (() => DateTime.Now);
    }

    public IReadOnlyDictionary<string, int> Returnable(string receiptNo)
    {
        var sale = Original(receiptNo);
        var returned = AlreadyReturned(receiptNo);
        return sale.Lines.ToDictionary(l => l.Sku, l => l.Quantity - returned.GetValueOrDefault(l.Sku));
    }

    public Sale Return(string receiptNo, IReadOnlyDictionary<string, int> quantities,
        PaymentMethod refundMethod = PaymentMethod.Cash, bool restock = true, string reason = "")
    {
        var sale = Original(receiptNo);
        var returned = AlreadyReturned(receiptNo);
        var lines = new List<SaleLine>();

        foreach (var (sku, qty) in quantities.Where(kv => kv.Value != 0))
        {
            var line = sale.Lines.FirstOrDefault(l => l.Sku.Equals(sku, StringComparison.OrdinalIgnoreCase))
                       ?? throw new CheckoutException($"{sku} is not on receipt {receiptNo}.");
            var before = returned.GetValueOrDefault(line.Sku);
            if (qty < 0 || before + qty > line.Quantity)
                throw new CheckoutException($"Can return at most {line.Quantity - before} x {line.Name}.");

            // refund the difference between cumulative shares so partial returns never drift by a paisa
            decimal Share(decimal amount, int units) => Money.Round(amount * units / line.Quantity);
            var taxable = Share(line.TaxableValue, before + qty) - Share(line.TaxableValue, before);
            var tax = Share(line.Tax, before + qty) - Share(line.Tax, before);
            var discount = Share(line.Discount, before + qty) - Share(line.Discount, before);

            lines.Add(line with
            {
                Quantity = -qty,
                TaxableValue = -taxable,
                Tax = -tax,
                Discount = -discount,
            });
        }
        if (lines.Count == 0) throw new CheckoutException("Nothing to return.");

        var exact = lines.Sum(l => l.Total);
        var refund = Math.Round(exact, 0, MidpointRounding.AwayFromZero);
        var now = _now();
        var day = DateOnly.FromDateTime(now);
        var ret = new Sale
        {
            ReceiptNo = ReceiptNumbers.Format(day, _sales.LastSequence(day) + 1),
            Kind = SaleKind.Return,
            OriginalReceiptNo = sale.ReceiptNo,
            Timestamp = now,
            Note = reason,
            Lines = lines,
            RoundOff = refund - exact,
            Payments = new[] { new Payment(refundMethod, refund) },
        };
        _sales.Add(ret);

        if (restock)
        {
            _ledger.Append(lines.Select(l => new StockMovement
            {
                Sku = l.Sku,
                Quantity = -l.Quantity,
                Type = MovementType.Return,
                UnitCost = l.UnitCost,
                Timestamp = now,
                Reference = ret.ReceiptNo,
            }));
        }
        return ret;
    }

    private Sale Original(string receiptNo)
    {
        var sale = _sales.ByReceipt(receiptNo) ?? throw new CheckoutException($"Receipt {receiptNo} not found.");
        if (sale.Kind != SaleKind.Sale) throw new CheckoutException($"{receiptNo} is itself a return.");
        return sale;
    }

    private Dictionary<string, int> AlreadyReturned(string receiptNo) =>
        _sales.ReturnsFor(receiptNo).SelectMany(r => r.Lines)
            .GroupBy(l => l.Sku, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => -g.Sum(l => l.Quantity), StringComparer.OrdinalIgnoreCase);
}
