using Pos.Core.Inventory;

namespace Pos.Core.Tests;

public class ReorderTests
{
    [Fact]
    public void Fast_seller_is_flagged_before_its_fixed_level()
    {
        var t = new TestStore().Stocked(); // rice: 20 on hand, fixed level 5
        for (var day = 0; day < 4; day++)
        {
            t.Sell((TestStore.Rice, 3));
            t.Now = t.Now.AddDays(1);
        }
        // 12 sold in the last 28 days -> 0.43/day; point = max(5, ceil(0.43 x 5)) = 5; 8 on hand: not yet
        var planner = new ReorderPlanner(t.Store, t.Store, t.Inventory) { LookbackDays = 4 };
        // with a 4-day window it is 3/day: point = max(5, 15) = 15 and 8 on hand -> reorder
        var s = planner.Suggestions(t.Now).Single(x => x.Product.Sku == "RICE");
        Assert.Equal(3m, s.DailyUnits);
        Assert.Equal(15, s.ReorderPoint);
        Assert.Equal(2.7m, s.DaysOfCover);
        Assert.Equal(3 * 17 + 15 - 8, s.SuggestedQuantity); // cover lead time + 14 days, plus the reorder point
        Assert.Equal(s.SuggestedQuantity * 70m, s.EstimatedCost);

        var slow = new ReorderPlanner(t.Store, t.Store, t.Inventory) { LookbackDays = 28 };
        Assert.DoesNotContain(slow.Suggestions(t.Now), x => x.Product.Sku == "RICE");
    }

    [Fact]
    public void Item_at_fixed_level_with_no_sales_orders_its_usual_lot()
    {
        var t = new TestStore().Stocked();
        t.Inventory.Count("SOAP", 3);
        var s = new ReorderPlanner(t.Store, t.Store, t.Inventory).Suggestions(t.Now).Single(x => x.Product.Sku == "SOAP");
        Assert.Null(s.DaysOfCover);
        Assert.Equal(12, s.SuggestedQuantity);
    }
}
