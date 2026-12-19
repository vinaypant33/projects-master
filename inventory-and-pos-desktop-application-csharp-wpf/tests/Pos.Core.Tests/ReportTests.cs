using Pos.Core.Models;
using Pos.Core.Reports;

namespace Pos.Core.Tests;

public class ReportTests
{
    private static readonly DateOnly Day = new(2025, 7, 14);

    private static (TestStore Store, SalesReports Reports) Sample()
    {
        var t = new TestStore().Stocked();
        t.Sell((TestStore.Rice, 2), (TestStore.Soap, 1));   // 210 + 236 = 446
        t.Now = t.Now.AddHours(3);
        var s = t.Sell((TestStore.Soap, 1));                 // 236
        t.Returns.Return(s.ReceiptNo, new Dictionary<string, int> { ["SOAP"] = 1 }); // -236
        return (t, new SalesReports(t.Store));
    }

    [Fact]
    public void Daily_summary_nets_returns_and_computes_margin()
    {
        var d = Sample().Reports.Daily(Day, Day).Single();
        Assert.Equal(2, d.Receipts);
        Assert.Equal(1, d.Returns);
        Assert.Equal(3, d.Items);
        Assert.Equal(446m, d.NetSales);
        Assert.Equal(400m, d.TaxableValue);
        Assert.Equal(260m, d.Cost);            // 2 x 70 + 1 x 120
        Assert.Equal(140m, d.GrossMargin);
        Assert.Equal(35.0m, d.MarginPercent);
    }

    [Fact]
    public void Gst_is_split_into_cgst_and_sgst_by_rate()
    {
        var gst = Sample().Reports.Gst(Day, Day);
        var five = gst.Single(g => g.Rate == 0.05m);
        var eighteen = gst.Single(g => g.Rate == 0.18m);
        Assert.Equal(200m, five.TaxableValue);
        Assert.Equal(5m, five.Cgst);
        Assert.Equal(5m, five.Sgst);
        Assert.Equal(36m, eighteen.Total);
    }

    [Fact]
    public void Cash_takings_are_net_of_change()
    {
        var t = new TestStore().Stocked();
        var cart = new Pos.Core.Sales.Cart();
        cart.Add(TestStore.Soap);
        t.Checkout.Checkout(cart, new[] { new Payment(PaymentMethod.Cash, 500m) });
        var cash = new SalesReports(t.Store).ByPayment(Day, Day).Single();
        Assert.Equal(236m, cash.Amount);
    }

    [Fact]
    public void Category_top_products_and_hourly()
    {
        var r = Sample().Reports;
        Assert.Equal("Staples", r.ByCategory(Day, Day).First().Category);
        Assert.Equal("RICE", r.TopProducts(Day, Day, 1).Single().Sku);
        var hours = r.Hourly(Day, Day);
        Assert.Equal(446m, hours[10]);
        Assert.Equal(0m, hours[13]); // sale and its refund in the same hour
    }
}
