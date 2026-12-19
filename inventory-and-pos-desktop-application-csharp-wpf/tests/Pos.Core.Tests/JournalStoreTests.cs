using Pos.Core.Data;

namespace Pos.Core.Tests;

public sealed class JournalStoreTests : IDisposable
{
    private readonly string _dir = Path.Combine(Path.GetTempPath(), "pos-tests-" + Guid.NewGuid().ToString("N"));

    public void Dispose()
    {
        if (Directory.Exists(_dir)) Directory.Delete(_dir, recursive: true);
    }

    [Fact]
    public void Journals_replay_into_the_same_state()
    {
        using var first = new JournalStore(_dir);
        var t = new TestStore(first).Stocked();
        var sale = t.Sell((TestStore.Rice, 3));
        t.Returns.Return(sale.ReceiptNo, new Dictionary<string, int> { ["RICE"] = 1 });

        // read while the first store still holds the journals open
        using var second = new JournalStore(_dir);
        var reopened = new TestStore(second);
        Assert.Equal(18, reopened.Inventory.OnHand("RICE"));
        Assert.Equal(70m, reopened.Inventory.AverageCost("RICE"));
        Assert.NotNull(reopened.Store.ByReceipt(sale.ReceiptNo));
        Assert.Single(reopened.Store.ReturnsFor(sale.ReceiptNo));
        Assert.Equal(2, reopened.Store.LastSequence(new DateOnly(2025, 7, 14)));
    }

    [Fact]
    public void A_torn_last_line_is_skipped()
    {
        using (var first = new JournalStore(_dir)) new TestStore(first).Stocked();
        File.AppendAllText(Path.Combine(_dir, "movements.jsonl"), "{\"Sku\":\"RICE\",\"Quan");
        using var second = new JournalStore(_dir);
        var reopened = new TestStore(second);
        Assert.Equal(20, reopened.Inventory.OnHand("RICE"));
    }
}
