using Pos.Core.Sales;

namespace Pos.Core.Tests;

public class CartTests
{
    [Fact]
    public void Gst_is_added_per_line()
    {
        var cart = new Cart();
        cart.Add(TestStore.Soap, 2);
        var t = cart.Totals();
        Assert.Equal(400m, t.TaxableValue);
        Assert.Equal(72m, t.Tax);
        Assert.Equal(472m, t.Total);
    }

    [Fact]
    public void Adding_the_same_product_merges_lines()
    {
        var cart = new Cart();
        cart.Add(TestStore.Rice);
        cart.Add(TestStore.Rice, 2);
        Assert.Single(cart.Lines);
        Assert.Equal(3, cart.Lines[0].Quantity);
        cart.SetQuantity("RICE", 0);
        Assert.True(cart.IsEmpty);
    }

    [Fact]
    public void Line_discount_and_round_off()
    {
        var cart = new Cart();
        cart.Add(TestStore.Soap, 1);
        cart.SetLineDiscount("SOAP", 10);
        var t = cart.Totals();
        Assert.Equal(180m, t.TaxableValue);
        Assert.Equal(32.40m, t.Tax);
        Assert.Equal(-0.40m, t.RoundOff);
        Assert.Equal(212m, t.Total);
    }

    [Fact]
    public void Basket_discount_is_spread_by_value_before_tax()
    {
        var cart = new Cart();
        cart.Add(TestStore.Soap, 1);  // 200 @ 18%
        cart.Add(TestStore.Rice, 1);  // 100 @ 5%
        cart.SetBasketDiscount(50m);
        var t = cart.Totals();

        Assert.Equal(33.33m, t.Lines[0].BasketDiscount);
        Assert.Equal(16.67m, t.Lines[1].BasketDiscount);
        Assert.Equal(250m, t.TaxableValue);
        Assert.Equal(30.00m, t.Lines[0].Tax); // 166.67 x 18%
        Assert.Equal(4.17m, t.Lines[1].Tax);  // 83.33 x 5%
        Assert.Equal(284m, t.Total);
    }

    [Fact]
    public void Basket_discount_cannot_exceed_the_basket()
    {
        var cart = new Cart();
        cart.Add(TestStore.Rice, 1);
        cart.SetBasketDiscount(500m);
        Assert.Equal(0m, cart.Totals().Total);
        Assert.Throws<ArgumentOutOfRangeException>(() => cart.SetLineDiscount("RICE", 120));
    }

    [Theory]
    [InlineData(100, new[] { 1.0, 1.0, 1.0 }, new[] { 33.34, 33.33, 33.33 })]
    [InlineData(0.05, new[] { 1.0, 1.0 }, new[] { 0.03, 0.02 })]
    [InlineData(10, new[] { 3.0, 1.0 }, new[] { 7.5, 2.5 })]
    public void Allocation_adds_up_to_the_paisa(decimal amount, double[] weights, double[] expected)
    {
        var parts = Money.Allocate(amount, weights.Select(w => (decimal)w).ToList());
        Assert.Equal(expected.Select(e => (decimal)e), parts);
        Assert.Equal(amount, parts.Sum());
    }
}
