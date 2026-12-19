using System.Collections.ObjectModel;
using System.Globalization;
using Pos.Core.Data;
using Pos.Core.Inventory;
using Pos.Core.Models;
using Pos.Wpf.Mvvm;
using Pos.Wpf.Services;

namespace Pos.Wpf.ViewModels;

/// <summary>Catalogue maintenance and stock operations (receive, count, write off).</summary>
public sealed class ProductsViewModel : ObservableObject
{
    private readonly IProductRepository _products;
    private readonly InventoryService _inventory;
    private readonly IDialogService _dialogs;
    private List<StockLevel> _all = new();
    private StockLevel? _selected;
    private string _search = "";
    private bool _lowOnly;

    private string _sku = "", _name = "", _category = "", _barcode = "", _price = "", _taxRate = "0.18";
    private string _reorderLevel = "", _reorderQty = "";
    private bool _isActive = true;
    private string _stockQty = "", _stockCost = "", _stockNote = "";

    public ProductsViewModel(IProductRepository products, InventoryService inventory, IDialogService dialogs)
    {
        _products = products;
        _inventory = inventory;
        _dialogs = dialogs;
        NewCommand = new RelayCommand(New);
        SaveCommand = new RelayCommand(Save, () => Sku.Trim().Length > 0 && Name.Trim().Length > 0);
        ReceiveCommand = new RelayCommand(Receive, () => Selected is not null);
        CountCommand = new RelayCommand(Count, () => Selected is not null);
        WriteOffCommand = new RelayCommand(WriteOff, () => Selected is not null);
        Reload();
    }

    public event EventHandler? StockChanged;

    public ObservableCollection<StockLevel> Levels { get; } = new();
    public IReadOnlyList<decimal> TaxRates { get; } = new[] { 0m, 0.05m, 0.12m, 0.18m, 0.28m };

    public RelayCommand NewCommand { get; }
    public RelayCommand SaveCommand { get; }
    public RelayCommand ReceiveCommand { get; }
    public RelayCommand CountCommand { get; }
    public RelayCommand WriteOffCommand { get; }

    public string Search { get => _search; set { if (Set(ref _search, value)) Filter(); } }
    public bool LowOnly { get => _lowOnly; set { if (Set(ref _lowOnly, value)) Filter(); } }

    public StockLevel? Selected
    {
        get => _selected;
        set { if (Set(ref _selected, value) && value is not null) Load(value.Product); }
    }

    public string Sku { get => _sku; set => Set(ref _sku, value); }
    public string Name { get => _name; set => Set(ref _name, value); }
    public string Category { get => _category; set => Set(ref _category, value); }
    public string Barcode { get => _barcode; set => Set(ref _barcode, value); }
    public string Price { get => _price; set => Set(ref _price, value); }
    public string TaxRate { get => _taxRate; set => Set(ref _taxRate, value); }
    public string ReorderLevel { get => _reorderLevel; set => Set(ref _reorderLevel, value); }
    public string ReorderQuantity { get => _reorderQty; set => Set(ref _reorderQty, value); }
    public bool IsActive { get => _isActive; set => Set(ref _isActive, value); }

    public string StockQuantity { get => _stockQty; set => Set(ref _stockQty, value); }
    public string StockCost { get => _stockCost; set => Set(ref _stockCost, value); }
    public string StockNote { get => _stockNote; set => Set(ref _stockNote, value); }

    public decimal StockValue => _all.Sum(l => l.Value);
    public int LowCount => _all.Count(l => l.NeedsReorder);

    public void Reload()
    {
        var keep = Selected?.Product.Sku;
        _all = _inventory.Levels().ToList();
        Filter();
        Selected = Levels.FirstOrDefault(l => l.Product.Sku == keep);
        OnPropertyChanged(nameof(StockValue));
        OnPropertyChanged(nameof(LowCount));
    }

    private void Filter()
    {
        Levels.Clear();
        foreach (var l in _all.Where(l => (!LowOnly || l.NeedsReorder) && Matches(l.Product))) Levels.Add(l);
    }

    private bool Matches(Product p) =>
        Search.Length == 0
        || p.Sku.Contains(Search, StringComparison.OrdinalIgnoreCase)
        || p.Name.Contains(Search, StringComparison.OrdinalIgnoreCase)
        || p.Category.Contains(Search, StringComparison.OrdinalIgnoreCase)
        || p.Barcode.StartsWith(Search, StringComparison.Ordinal);

    private void Load(Product p)
    {
        Sku = p.Sku;
        Name = p.Name;
        Category = p.Category;
        Barcode = p.Barcode;
        Price = p.Price.ToString(CultureInfo.CurrentCulture);
        TaxRate = p.TaxRate.ToString(CultureInfo.CurrentCulture);
        ReorderLevel = p.ReorderLevel.ToString(CultureInfo.CurrentCulture);
        ReorderQuantity = p.ReorderQuantity.ToString(CultureInfo.CurrentCulture);
        IsActive = p.IsActive;
        StockCost = _inventory.AverageCost(p.Sku).ToString("0.00", CultureInfo.CurrentCulture);
    }

    private void New()
    {
        Selected = null;
        var next = _all.Select(l => int.TryParse(l.Product.Sku.AsSpan(3), out var n) ? n : 0).DefaultIfEmpty(0).Max() + 1;
        Sku = $"SKU{next:D4}";
        Name = Category = Barcode = "";
        Price = "0";
        TaxRate = "0.18";
        ReorderLevel = "5";
        ReorderQuantity = "15";
        IsActive = true;
    }

    private void Save()
    {
        if (!Dec(Price, "Price", out var price) || !Dec(TaxRate, "GST rate", out var rate)
            || !Int(ReorderLevel, "Reorder level", out var level) || !Int(ReorderQuantity, "Reorder quantity", out var qty))
            return;
        if (Barcode.Length > 0 && !Ean13.IsValid(Barcode))
        {
            _dialogs.Error("The barcode is not a valid EAN-13 (13 digits with a correct check digit).");
            return;
        }
        try
        {
            _products.Save(new Product
            {
                Sku = Sku.Trim(), Name = Name.Trim(), Category = Category.Trim(), Barcode = Barcode.Trim(),
                Price = price, TaxRate = rate, ReorderLevel = level, ReorderQuantity = qty, IsActive = IsActive,
            });
        }
        catch (ArgumentException ex)
        {
            _dialogs.Error(ex.Message);
            return;
        }
        var sku = Sku.Trim();
        Reload();
        Selected = Levels.FirstOrDefault(l => l.Product.Sku == sku);
        StockChanged?.Invoke(this, EventArgs.Empty);
    }

    private void Receive() => Stock(() =>
    {
        if (!Int(StockQuantity, "Quantity", out var q) || !Dec(StockCost, "Unit cost", out var c)) return false;
        _inventory.Receive(Selected!.Product.Sku, q, c, StockNote);
        return true;
    });

    private void Count() => Stock(() =>
    {
        if (!Int(StockQuantity, "Counted quantity", out var q)) return false;
        _inventory.Count(Selected!.Product.Sku, q, StockNote.Length > 0 ? StockNote : "stock count");
        return true;
    });

    private void WriteOff() => Stock(() =>
    {
        if (!Int(StockQuantity, "Quantity", out var q)) return false;
        _inventory.WriteOff(Selected!.Product.Sku, q, StockNote.Length > 0 ? StockNote : "written off");
        return true;
    });

    private void Stock(Func<bool> action)
    {
        try
        {
            if (!action()) return;
        }
        catch (Exception ex) when (ex is ArgumentException or InvalidOperationException)
        {
            _dialogs.Error(ex.Message);
            return;
        }
        StockQuantity = StockNote = "";
        Reload();
        StockChanged?.Invoke(this, EventArgs.Empty);
    }

    private bool Dec(string text, string field, out decimal value)
    {
        if (decimal.TryParse(text, NumberStyles.Number, CultureInfo.CurrentCulture, out value) && value >= 0) return true;
        _dialogs.Error($"{field} must be a number of zero or more.");
        return false;
    }

    private bool Int(string text, string field, out int value)
    {
        if (int.TryParse(text, NumberStyles.Integer, CultureInfo.CurrentCulture, out value) && value >= 0) return true;
        _dialogs.Error($"{field} must be a whole number of zero or more.");
        return false;
    }
}
