using Pos.Core.Data;
using Pos.Core.Inventory;
using Pos.Core.Models;
using Pos.Core.Sales;

namespace Pos.Core.Tests;

/// <summary>A tiny shop with a controllable clock.</summary>
internal sealed class TestStore
{
    public DateTime Now = new(2025, 7, 14, 10, 0, 0);

    public static readonly Product Rice = new()
    {
        Sku = "RICE", Name = "Rice 1kg", Category = "Staples", Barcode = "8901234000017", Price = 100m, TaxRate = 0.05m,
        ReorderLevel = 5, ReorderQuantity = 20,
    };

    public static readonly Product Soap = new()
    {
        Sku = "SOAP", Name = "Soap 125g", Category = "Personal care", Barcode = "8901234000024", Price = 200m, TaxRate = 0.18m,
        ReorderLevel = 3, ReorderQuantity = 12,
    };

    public static readonly Product Pen = new()
    {
        Sku = "PEN", Name = "Pen", Category = "Stationery", Barcode = "8901234000031", Price = 9.99m, TaxRate = 0.12m,
    };

    public TestStore(InMemoryStore? store = null)
    {
        Store = store ?? new InMemoryStore();
        Inventory = new InventoryService(Store, Store, () => Now);
        Checkout = new CheckoutService(Store, Store, Inventory, () => Now);
        Returns = new ReturnService(Store, Store, () => Now);
    }

    public InMemoryStore Store { get; }
    public InventoryService Inventory { get; }
    public CheckoutService Checkout { get; }
    public ReturnService Returns { get; }

    public TestStore Stocked()
    {
        foreach (var p in new[] { Rice, Soap, Pen }) Store.Save(p);
        Inventory.Receive("RICE", 20, 70m, "PO-1");
        Inventory.Receive("SOAP", 10, 120m, "PO-1");
        Inventory.Receive("PEN", 100, 4m, "PO-1");
        return this;
    }

    public Sale Sell(params (Product Product, int Qty)[] items)
    {
        var cart = new Cart();
        foreach (var (p, q) in items) cart.Add(p, q);
        return Checkout.CheckoutExact(cart, PaymentMethod.Cash);
    }
}
