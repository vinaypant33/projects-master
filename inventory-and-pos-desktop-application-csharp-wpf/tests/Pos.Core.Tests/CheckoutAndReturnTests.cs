using Pos.Core.Data;
using Pos.Core.Models;
using Pos.Core.Sales;

namespace Pos.Core.Tests;

public class CheckoutAndReturnTests
{
    [Fact]
    public void Checkout_records_sale_reduces_stock_and_numbers_receipts()
    {
        var t = new TestStore().Stocked();
        var s1 = t.Sell((TestStore.Rice, 2), (TestStore.Soap, 1));
        var s2 = t.Sell((TestStore.Pen, 3));

        Assert.Equal("R20250714-0001", s1.ReceiptNo);
        Assert.Equal("R20250714-0002", s2.ReceiptNo);
        Assert.Equal(18, t.Inventory.OnHand("RICE"));
        Assert.Equal(9, t.Inventory.OnHand("SOAP"));
        Assert.Equal(70m, s1.Lines.Single(l => l.Sku == "RICE").UnitCost);
        Assert.Equal(446m, s1.Total); // 210 + 236

        t.Now = t.Now.AddDays(1);
        Assert.Equal("R20250715-0001", t.Sell((TestStore.Pen, 1)).ReceiptNo);
    }

    [Fact]
    public void Cannot_sell_more_than_stock()
    {
        var t = new TestStore().Stocked();
        var cart = new Cart();
        cart.Add(TestStore.Soap, 11);
        var ex = Assert.Throws<CheckoutException>(() => t.Checkout.CheckoutExact(cart, PaymentMethod.Upi));
        Assert.Contains("Only 10", ex.Message);
        Assert.False(cart.IsEmpty); // the cart survives a failed checkout
    }

    [Fact]
    public void Cash_gives_change_but_card_cannot_overpay()
    {
        var t = new TestStore().Stocked();
        var cart = new Cart();
        cart.Add(TestStore.Soap); // 236
        Assert.Throws<CheckoutException>(() => t.Checkout.Checkout(cart, new[] { new Payment(PaymentMethod.Card, 300m) }));
        Assert.Throws<CheckoutException>(() => t.Checkout.Checkout(cart, new[] { new Payment(PaymentMethod.Cash, 200m) }));

        var sale = t.Checkout.Checkout(cart, new[]
        {
            new Payment(PaymentMethod.Card, 100m),
            new Payment(PaymentMethod.Cash, 200m),
        });
        Assert.Equal(64m, sale.Change);
        Assert.True(cart.IsEmpty);
    }

    [Fact]
    public void Partial_returns_add_up_to_the_original_line_exactly()
    {
        var t = new TestStore().Stocked();
        var cart = new Cart();
        cart.Add(TestStore.Pen, 3);
        cart.SetBasketDiscount(1m);
        var sale = t.Checkout.CheckoutExact(cart, PaymentMethod.Cash);
        var line = sale.Lines.Single();

        var r1 = t.Returns.Return(sale.ReceiptNo, new Dictionary<string, int> { ["PEN"] = 1 });
        var r2 = t.Returns.Return(sale.ReceiptNo, new Dictionary<string, int> { ["PEN"] = 2 });

        Assert.Equal(-line.TaxableValue, r1.TaxableValue + r2.TaxableValue);
        Assert.Equal(-line.Tax, r1.Tax + r2.Tax);
        Assert.Equal(100, t.Inventory.OnHand("PEN"));
        Assert.Equal(SaleKind.Return, r1.Kind);
        Assert.Equal(sale.ReceiptNo, r1.OriginalReceiptNo);
        Assert.Equal(0, t.Returns.Returnable(sale.ReceiptNo)["PEN"]);
    }

    [Fact]
    public void Cannot_return_more_than_sold_or_return_a_return()
    {
        var t = new TestStore().Stocked();
        var sale = t.Sell((TestStore.Soap, 2));
        Assert.Throws<CheckoutException>(() =>
            t.Returns.Return(sale.ReceiptNo, new Dictionary<string, int> { ["SOAP"] = 3 }));
        var ret = t.Returns.Return(sale.ReceiptNo, new Dictionary<string, int> { ["SOAP"] = 1 }, restock: false);
        Assert.Equal(8, t.Inventory.OnHand("SOAP")); // damaged: not restocked
        Assert.Equal(-236m, ret.Total);
        Assert.Throws<CheckoutException>(() =>
            t.Returns.Return(ret.ReceiptNo, new Dictionary<string, int> { ["SOAP"] = 1 }));
        Assert.Throws<CheckoutException>(() =>
            t.Returns.Return(sale.ReceiptNo, new Dictionary<string, int> { ["RICE"] = 1 }));
    }

    [Fact]
    public void Duplicate_barcodes_are_rejected()
    {
        var store = new InMemoryStore();
        store.Save(TestStore.Rice);
        Assert.Throws<ArgumentException>(() => store.Save(TestStore.Soap with { Barcode = TestStore.Rice.Barcode }));
    }
}
