using System.Collections.ObjectModel;
using System.Globalization;
using Pos.Core.Data;
using Pos.Core.Inventory;
using Pos.Core.Models;
using Pos.Core.Sales;
using Pos.Wpf.Mvvm;
using Pos.Wpf.Services;

namespace Pos.Wpf.ViewModels;

/// <summary>The till: scan or search, adjust the basket, take payment, print, and refund.</summary>
public sealed class SaleViewModel : ObservableObject
{
    private readonly IProductRepository _products;
    private readonly InventoryService _inventory;
    private readonly CheckoutService _checkout;
    private readonly ReturnService _returns;
    private readonly ISalesRepository _sales;
    private readonly IDialogService _dialogs;
    private readonly ReceiptPrinter _printer = new();
    private readonly Cart _cart = new();

    private string _scan = "", _basketDiscount = "", _tendered = "", _receipt = "", _returnNo = "";
    private PaymentMethod _method = PaymentMethod.Upi;
    private PricedLine? _selectedLine;
    private CartTotals _totals;

    public SaleViewModel(IProductRepository products, ISalesRepository sales, IStockLedger ledger,
        InventoryService inventory, IDialogService dialogs)
    {
        _products = products;
        _sales = sales;
        _inventory = inventory;
        _dialogs = dialogs;
        _checkout = new CheckoutService(sales, ledger, inventory);
        _returns = new ReturnService(sales, ledger);
        _totals = _cart.Totals();

        ScanCommand = new RelayCommand(Scan, () => Scanned.Trim().Length > 0);
        AddCommand = new RelayCommand(p => { if (p is Product prod) AddProduct(prod); });
        PlusCommand = new RelayCommand(() => ChangeQuantity(+1), () => SelectedLine is not null);
        MinusCommand = new RelayCommand(() => ChangeQuantity(-1), () => SelectedLine is not null);
        RemoveCommand = new RelayCommand(RemoveLine, () => SelectedLine is not null);
        ClearCommand = new RelayCommand(Clear, () => !_cart.IsEmpty);
        PayCommand = new RelayCommand(Pay, () => !_cart.IsEmpty);
        RefundCommand = new RelayCommand(Refund, () => ReturnReceiptNo.Trim().Length > 0);
    }

    public event EventHandler? SaleCompleted;

    public ObservableCollection<PricedLine> Lines { get; } = new();
    public ObservableCollection<Product> Matches { get; } = new();
    public IReadOnlyList<PaymentMethod> Methods { get; } = Enum.GetValues<PaymentMethod>();

    public RelayCommand ScanCommand { get; }
    public RelayCommand AddCommand { get; }
    public RelayCommand PlusCommand { get; }
    public RelayCommand MinusCommand { get; }
    public RelayCommand RemoveCommand { get; }
    public RelayCommand ClearCommand { get; }
    public RelayCommand PayCommand { get; }
    public RelayCommand RefundCommand { get; }

    /// <summary>Barcode, SKU or part of a name. Barcode scanners type the digits and press Enter.</summary>
    public string Scanned
    {
        get => _scan;
        set { if (Set(ref _scan, value)) Search(); }
    }

    public PricedLine? SelectedLine { get => _selectedLine; set => Set(ref _selectedLine, value); }

    public string BasketDiscountPercent
    {
        get => _basketDiscount;
        set
        {
            if (!Set(ref _basketDiscount, value)) return;
            var pct = decimal.TryParse(value, NumberStyles.Number, CultureInfo.CurrentCulture, out var v) ? v : 0;
            _cart.SetBasketDiscountPercent(Math.Clamp(pct, 0, 100));
            Refresh();
        }
    }

    public PaymentMethod Method { get => _method; set => Set(ref _method, value); }
    public string Tendered { get => _tendered; set => Set(ref _tendered, value); }
    public string LastReceipt { get => _receipt; set => Set(ref _receipt, value); }
    public string ReturnReceiptNo { get => _returnNo; set => Set(ref _returnNo, value); }

    public CartTotals Totals => _totals;

    private void Search()
    {
        Matches.Clear();
        var q = Scanned.Trim();
        if (q.Length < 2) return;
        foreach (var p in _products.All().Where(p => p.IsActive &&
                     (p.Name.Contains(q, StringComparison.OrdinalIgnoreCase) || p.Sku.Equals(q, StringComparison.OrdinalIgnoreCase)
                      || p.Barcode.StartsWith(q, StringComparison.Ordinal))).Take(12))
            Matches.Add(p);
    }

    private void Scan()
    {
        var q = Scanned.Trim();
        var product = _products.ByBarcode(q) ?? _products.BySku(q) ?? (Matches.Count == 1 ? Matches[0] : null);
        if (product is null)
        {
            _dialogs.Error($"No product with barcode or SKU '{q}'. Pick one from the list.");
            return;
        }
        AddProduct(product);
    }

    private void AddProduct(Product p)
    {
        var inCart = _cart.Lines.FirstOrDefault(l => l.Product.Sku == p.Sku)?.Quantity ?? 0;
        if (inCart + 1 > _inventory.OnHand(p.Sku))
        {
            _dialogs.Error($"{p.Name}: only {_inventory.OnHand(p.Sku)} in stock.");
            return;
        }
        _cart.Add(p);
        Scanned = "";
        Refresh(p.Sku);
    }

    private void ChangeQuantity(int delta)
    {
        if (SelectedLine is null) return;
        var sku = SelectedLine.Product.Sku;
        var qty = SelectedLine.Quantity + delta;
        if (delta > 0 && qty > _inventory.OnHand(sku))
        {
            _dialogs.Error($"Only {_inventory.OnHand(sku)} in stock.");
            return;
        }
        _cart.SetQuantity(sku, qty);
        Refresh(sku);
    }

    private void RemoveLine()
    {
        if (SelectedLine is null) return;
        _cart.Remove(SelectedLine.Product.Sku);
        Refresh();
    }

    private void Clear()
    {
        _cart.Clear();
        _basketDiscount = "";
        OnPropertyChanged(nameof(BasketDiscountPercent));
        Refresh();
    }

    private void Pay()
    {
        var due = _totals.Total;
        var amount = due;
        if (Tendered.Trim().Length > 0 &&
            !decimal.TryParse(Tendered, NumberStyles.Number, CultureInfo.CurrentCulture, out amount))
        {
            _dialogs.Error("Tendered amount must be a number.");
            return;
        }
        try
        {
            var sale = _checkout.Checkout(_cart, new[] { new Payment(Method, amount) });
            LastReceipt = _printer.Format(sale);
            Tendered = "";
            Clear();
            SaleCompleted?.Invoke(this, EventArgs.Empty);
        }
        catch (CheckoutException ex)
        {
            _dialogs.Error(ex.Message);
        }
    }

    private void Refund()
    {
        var no = ReturnReceiptNo.Trim();
        try
        {
            var returnable = _returns.Returnable(no).Where(kv => kv.Value > 0).ToDictionary(kv => kv.Key, kv => kv.Value);
            if (returnable.Count == 0)
            {
                _dialogs.Info($"Everything on {no} has already been returned.");
                return;
            }
            var original = _sales.ByReceipt(no)!;
            if (!_dialogs.Confirm($"Refund all remaining items on {no} ({original.Timestamp:dd MMM HH:mm}) and put them back in stock?"))
                return;
            var ret = _returns.Return(no, returnable, PaymentMethod.Cash, restock: true, reason: "refund at till");
            LastReceipt = _printer.Format(ret);
            ReturnReceiptNo = "";
            SaleCompleted?.Invoke(this, EventArgs.Empty);
        }
        catch (CheckoutException ex)
        {
            _dialogs.Error(ex.Message);
        }
    }

    private void Refresh(string? select = null)
    {
        _totals = _cart.Totals();
        Lines.Clear();
        foreach (var l in _totals.Lines) Lines.Add(l);
        SelectedLine = Lines.FirstOrDefault(l => l.Product.Sku == select);
        OnPropertyChanged(nameof(Totals));
    }
}
