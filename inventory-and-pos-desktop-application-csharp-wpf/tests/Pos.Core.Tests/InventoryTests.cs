using Pos.Core.Models;
using Pos.Core.Seed;

namespace Pos.Core.Tests;

public class InventoryTests
{
    [Fact]
    public void Weighted_average_cost_blends_purchases_and_ignores_sales()
    {
        var t = new TestStore();
        t.Store.Save(TestStore.Rice);
        t.Inventory.Receive("RICE", 10, 50m);
        t.Inventory.Receive("RICE", 10, 60m);
        Assert.Equal(55m, t.Inventory.AverageCost("RICE"));

        t.Sell((TestStore.Rice, 5));
        Assert.Equal(55m, t.Inventory.AverageCost("RICE"));

        t.Inventory.Receive("RICE", 5, 70m);
        Assert.Equal(58.75m, t.Inventory.AverageCost("RICE")); // (15 x 55 + 5 x 70) / 20
        Assert.Equal(20, t.Inventory.OnHand("RICE"));
    }

    [Fact]
    public void Purchase_after_selling_out_starts_a_fresh_average()
    {
        var t = new TestStore();
        t.Store.Save(TestStore.Rice);
        t.Inventory.Receive("RICE", 2, 50m);
        t.Sell((TestStore.Rice, 2));
        t.Inventory.Receive("RICE", 4, 80m);
        Assert.Equal(80m, t.Inventory.AverageCost("RICE"));
    }

    [Fact]
    public void Stock_count_posts_the_difference()
    {
        var t = new TestStore().Stocked();
        var m = t.Inventory.Count("SOAP", 7, "monthly count");
        Assert.NotNull(m);
        Assert.Equal(-3, m!.Quantity);
        Assert.Equal(MovementType.Adjustment, m.Type);
        Assert.Equal(7, t.Inventory.OnHand("SOAP"));
        Assert.Null(t.Inventory.Count("SOAP", 7));
    }

    [Fact]
    public void Cannot_write_off_more_than_on_hand_or_receive_unknown_sku()
    {
        var t = new TestStore().Stocked();
        Assert.Throws<InvalidOperationException>(() => t.Inventory.WriteOff("SOAP", 11, "damaged"));
        Assert.Throws<KeyNotFoundException>(() => t.Inventory.Receive("NOPE", 1, 1m));
        Assert.Throws<ArgumentOutOfRangeException>(() => t.Inventory.Receive("SOAP", 0, 1m));
    }

    [Fact]
    public void Stock_value_and_reorder_flag()
    {
        var t = new TestStore().Stocked();
        t.Sell((TestStore.Soap, 7));
        var soap = t.Inventory.Level("SOAP");
        Assert.Equal(3, soap.OnHand);
        Assert.True(soap.NeedsReorder);
        Assert.Equal(360m, soap.Value);
        Assert.False(t.Inventory.Level("RICE").NeedsReorder);
    }

    [Fact]
    public void Ean13_check_digit()
    {
        Assert.True(Ean13.IsValid("4006381333931"));
        Assert.False(Ean13.IsValid("4006381333932"));
        Assert.Equal(1, Ean13.CheckDigit("400638133393"));
    }

    [Fact]
    public void Catalogue_is_deterministic_with_unique_valid_barcodes()
    {
        var a = new Catalogue(7).Products();
        var b = new Catalogue(7).Products();
        Assert.Equal(a.Select(p => p.Price), b.Select(p => p.Price));
        Assert.All(a, p => Assert.True(Ean13.IsValid(p.Barcode), p.Barcode));
        Assert.Equal(a.Count, a.Select(p => p.Barcode).Distinct().Count());
    }
}
