using System.Collections.ObjectModel;
using Pos.Core.Data;
using Pos.Core.Inventory;
using Pos.Core.Reports;
using Pos.Wpf.Mvvm;

namespace Pos.Wpf.ViewModels;

public sealed class ReportsViewModel : ObservableObject
{
    private readonly SalesReports _reports;
    private readonly ReorderPlanner _planner;
    private DateTime _from, _to;
    private decimal _netSales, _margin, _marginPct, _tax;
    private int _receipts;

    public ReportsViewModel(ISalesRepository sales, IProductRepository products, IStockLedger ledger, InventoryService inventory)
    {
        _reports = new SalesReports(sales);
        _planner = new ReorderPlanner(products, ledger, inventory);
        _to = DateTime.Today;
        _from = _to.AddDays(-29);
        RefreshCommand = new RelayCommand(Refresh);
        Refresh();
    }

    public RelayCommand RefreshCommand { get; }
    public ObservableCollection<DaySummary> Days { get; } = new();
    public ObservableCollection<CategorySales> Categories { get; } = new();
    public ObservableCollection<ProductSales> TopProducts { get; } = new();
    public ObservableCollection<GstLine> Gst { get; } = new();
    public ObservableCollection<PaymentTotal> Payments { get; } = new();
    public ObservableCollection<ReorderSuggestion> Reorder { get; } = new();

    public DateTime From { get => _from; set { if (Set(ref _from, value)) Refresh(); } }
    public DateTime To { get => _to; set { if (Set(ref _to, value)) Refresh(); } }

    public int Receipts { get => _receipts; private set => Set(ref _receipts, value); }
    public decimal NetSales { get => _netSales; private set => Set(ref _netSales, value); }
    public decimal Tax { get => _tax; private set => Set(ref _tax, value); }
    public decimal GrossMargin { get => _margin; private set => Set(ref _margin, value); }
    public decimal MarginPercent { get => _marginPct; private set => Set(ref _marginPct, value); }

    public void Refresh()
    {
        var from = DateOnly.FromDateTime(From);
        var to = DateOnly.FromDateTime(To);
        Fill(Days, _reports.Daily(from, to).Reverse());
        Fill(Categories, _reports.ByCategory(from, to));
        Fill(TopProducts, _reports.TopProducts(from, to, 15));
        Fill(Gst, _reports.Gst(from, to));
        Fill(Payments, _reports.ByPayment(from, to));
        Fill(Reorder, _planner.Suggestions(DateTime.Now));

        Receipts = Days.Sum(d => d.Receipts);
        NetSales = Days.Sum(d => d.NetSales);
        Tax = Days.Sum(d => d.Tax);
        GrossMargin = Days.Sum(d => d.GrossMargin);
        var taxable = Days.Sum(d => d.TaxableValue);
        MarginPercent = taxable == 0 ? 0 : Math.Round(100 * GrossMargin / taxable, 1);
    }

    private static void Fill<T>(ObservableCollection<T> target, IEnumerable<T> items)
    {
        target.Clear();
        foreach (var i in items) target.Add(i);
    }
}
