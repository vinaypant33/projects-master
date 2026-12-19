using Pos.Core.Sales;

namespace Pos.Core.Tests;

public class ReceiptTests
{
    [Fact]
    public void Receipt_lines_fit_the_paper_and_show_tax_split()
    {
        var t = new TestStore().Stocked();
        var cart = new Cart();
        cart.Add(TestStore.Soap);
        cart.Add(TestStore.Rice, 2);
        cart.SetLineDiscount("SOAP", 10);
        var sale = t.Checkout.Checkout(cart, new[] { new Pos.Core.Models.Payment(Pos.Core.Models.PaymentMethod.Cash, 500m) });

        var text = new ReceiptPrinter().Format(sale);
        var lines = text.Split(Environment.NewLine, StringSplitOptions.RemoveEmptyEntries);

        Assert.All(lines, l => Assert.True(l.Length <= 40, $"'{l}' is {l.Length} wide"));
        Assert.Contains(lines, l => l.StartsWith("No R20250714-0001"));
        Assert.Contains(lines, l => l.StartsWith("  CGST 9%") && l.EndsWith("16.20"));
        Assert.Contains(lines, l => l.StartsWith("  CGST 2.5%") && l.EndsWith("5.00"));
        Assert.Contains(lines, l => l.StartsWith("TOTAL") && l.EndsWith("422.00")); // 212.40 + 210 - 0.40
        Assert.Contains(lines, l => l.StartsWith("Change") && l.EndsWith("78.00"));
    }

    [Fact]
    public void Return_prints_as_credit_note()
    {
        var t = new TestStore().Stocked();
        var sale = t.Sell((TestStore.Rice, 1));
        var ret = t.Returns.Return(sale.ReceiptNo, new Dictionary<string, int> { ["RICE"] = 1 });
        var text = new ReceiptPrinter().Format(ret);
        Assert.Contains("CREDIT NOTE", text);
        Assert.Contains($"Against {sale.ReceiptNo}", text);
        Assert.Contains("-105.00", text);
    }
}
