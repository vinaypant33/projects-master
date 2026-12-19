using Pos.Core.Data;
using Pos.Core.Inventory;
using Pos.Core.Models;

namespace Pos.Core.Sales;

public sealed class CheckoutException(string message) : InvalidOperationException(message);

/// <summary>Turns a cart and payments into a recorded sale and the matching stock movements.</summary>
public sealed class CheckoutService
{
    private readonly ISalesRepository _sales;
    private readonly IStockLedger _ledger;
    private readonly InventoryService _inventory;
    private readonly Func<DateTime> _now;

    public CheckoutService(ISalesRepository sales, IStockLedger ledger, InventoryService inventory,
        Func<DateTime>? now = null)
    {
        _sales = sales;
        _ledger = ledger;
        _inventory = inventory;
        _now = now ?? (() => DateTime.Now);
    }

    /// <summary>Allow selling more than the recorded stock (e.g. goods on the shelf not yet received).</summary>
    public bool AllowNegativeStock { get; init; }

    public string Cashier { get; set; } = "till-1";

    public Sale Checkout(Cart cart, IReadOnlyCollection<Payment> payments)
    {
        if (cart.IsEmpty) throw new CheckoutException("The cart is empty.");
        if (payments.Any(p => p.Amount <= 0)) throw new CheckoutException("Payment amounts must be positive.");

        if (!AllowNegativeStock)
        {
            foreach (var line in cart.Lines)
            {
                var onHand = _inventory.OnHand(line.Product.Sku);
                if (line.Quantity > onHand)
                    throw new CheckoutException($"Only {onHand} x {line.Product.Name} in stock.");
            }
        }

        var totals = cart.Totals();
        var paid = payments.Sum(p => p.Amount);
        if (paid < totals.Total)
            throw new CheckoutException($"Paid {paid:0.00} of {totals.Total:0.00}.");
        var cash = payments.Where(p => p.Method == PaymentMethod.Cash).Sum(p => p.Amount);
        if (paid - totals.Total > cash)
            throw new CheckoutException("Card and UPI payments cannot be more than the amount due.");

        var now = _now();
        var day = DateOnly.FromDateTime(now);
        var sale = new Sale
        {
            ReceiptNo = ReceiptNumbers.Format(day, _sales.LastSequence(day) + 1),
            Timestamp = now,
            Cashier = Cashier,
            RoundOff = totals.RoundOff,
            Payments = payments.ToList(),
            Lines = totals.Lines.Select(l => new SaleLine
            {
                Sku = l.Product.Sku,
                Name = l.Product.Name,
                Category = l.Product.Category,
                Quantity = l.Quantity,
                UnitPrice = l.Product.Price,
                TaxRate = l.Product.TaxRate,
                Discount = l.Discount,
                TaxableValue = l.TaxableValue,
                Tax = l.Tax,
                UnitCost = _inventory.AverageCost(l.Product.Sku),
            }).ToList(),
        };

        _sales.Add(sale);
        _ledger.Append(sale.Lines.Select(l => new StockMovement
        {
            Sku = l.Sku,
            Quantity = -l.Quantity,
            Type = MovementType.Sale,
            UnitCost = l.UnitCost,
            Timestamp = now,
            Reference = sale.ReceiptNo,
        }));
        cart.Clear();
        return sale;
    }

    /// <summary>Convenience for the common case: one payment method for the exact amount.</summary>
    public Sale CheckoutExact(Cart cart, PaymentMethod method) =>
        Checkout(cart, new[] { new Payment(method, cart.Totals().Total) });
}
