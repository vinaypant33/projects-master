using Pos.Core.Models;

namespace Pos.Core.Seed;

/// <summary>
/// A synthetic neighbourhood-store catalogue with opening stock. All prices,
/// names and barcodes are generated from a seed; the barcodes use the 890
/// prefix and a valid EAN-13 check digit but belong to no real product.
/// </summary>
public sealed class Catalogue
{
    private static readonly (string Category, decimal Gst, decimal MinPrice, decimal MaxPrice, string[] Items)[] Sections =
    {
        ("Staples", 0.05m, 40, 450, new[]
        {
            "Basmati Rice 1kg", "Toor Dal 1kg", "Atta 5kg", "Sugar 1kg", "Iodised Salt 1kg",
            "Sunflower Oil 1L", "Poha 500g", "Besan 500g", "Moong Dal 500g", "Rava 500g",
        }),
        ("Beverages", 0.12m, 20, 520, new[]
        {
            "Tea Leaves 250g", "Instant Coffee 100g", "Mango Drink 600ml", "Soda 750ml",
            "Packaged Water 1L", "Green Tea 25 bags", "Health Drink 500g", "Lemon Squash 750ml",
        }),
        ("Snacks", 0.12m, 10, 180, new[]
        {
            "Salted Chips 52g", "Masala Peanuts 200g", "Cream Biscuits 120g", "Bhujia 400g",
            "Digestive Biscuits 250g", "Chocolate Bar 40g", "Instant Noodles 70g", "Popcorn 90g",
            "Rusk 300g", "Cookies 150g",
        }),
        ("Dairy", 0.05m, 25, 280, new[]
        {
            "Toned Milk 500ml", "Curd 400g", "Paneer 200g", "Butter 100g", "Cheese Slices 200g", "Ghee 500ml",
        }),
        ("Personal care", 0.18m, 35, 399, new[]
        {
            "Bath Soap 125g", "Shampoo 180ml", "Toothpaste 150g", "Toothbrush Soft", "Hair Oil 200ml",
            "Face Wash 100ml", "Hand Wash 200ml", "Talc 100g",
        }),
        ("Household", 0.18m, 30, 499, new[]
        {
            "Detergent Powder 1kg", "Dishwash Bar 200g", "Floor Cleaner 1L", "Toilet Cleaner 500ml",
            "Garbage Bags 30pc", "Scrub Pad 3pc", "Mosquito Coil 10pc", "Matchbox 10pc",
        }),
        ("Stationery", 0.12m, 5, 120, new[]
        {
            "Ball Pen Blue", "Notebook 172pg", "Pencil 10pc", "Eraser", "Glue Stick", "A4 Sheets 100",
        }),
    };

    private readonly Random _rng;

    public Catalogue(int seed = 7) => _rng = new Random(seed);

    public List<Product> Products()
    {
        var list = new List<Product>();
        var n = 0;
        foreach (var (category, gst, min, max, items) in Sections)
        {
            foreach (var item in items)
            {
                n++;
                var price = Math.Round(min + (decimal)_rng.NextDouble() * (max - min));
                // cheap, fast-moving lines are reordered sooner and in bigger lots
                var level = price < 60 ? _rng.Next(15, 30) : _rng.Next(5, 15);
                list.Add(new Product
                {
                    Sku = $"SKU{n:D4}",
                    Name = item,
                    Category = category,
                    Barcode = Ean13.Complete($"890{_rng.Next(1000, 9999)}{n:D5}"),
                    Price = price,
                    TaxRate = gst,
                    ReorderLevel = level,
                    ReorderQuantity = level * 3,
                });
            }
        }
        return list;
    }

    /// <summary>Opening stock: a purchase of 2-6x the reorder level at 62-85% of the selling price.</summary>
    public List<StockMovement> OpeningStock(IEnumerable<Product> products, DateTime when) =>
        products.Select(p => new StockMovement
        {
            Sku = p.Sku,
            Type = MovementType.Purchase,
            Quantity = p.ReorderLevel * _rng.Next(2, 7),
            UnitCost = CostFor(p),
            Timestamp = when,
            Reference = "OPENING",
        }).ToList();

    public decimal CostFor(Product p) => Math.Round(p.Price * (0.62m + (decimal)_rng.NextDouble() * 0.23m), 2);
}
