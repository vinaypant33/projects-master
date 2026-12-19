using Pos.Core.Data;
using Pos.Core.Inventory;
using Pos.Wpf.Mvvm;
using Pos.Wpf.Services;

namespace Pos.Wpf.ViewModels;

public sealed class MainViewModel : ObservableObject
{
    public MainViewModel(JournalStore store, IDialogService dialogs)
    {
        DataFolder = store.Folder;
        var inventory = new InventoryService(store, store);
        Sale = new SaleViewModel(store, store, store, inventory, dialogs);
        Products = new ProductsViewModel(store, inventory, dialogs);
        Reports = new ReportsViewModel(store, store, store, inventory);

        // a sale or refund changes stock and the figures; a stock change changes reorder advice
        Sale.SaleCompleted += (_, _) =>
        {
            Products.Reload();
            Reports.Refresh();
        };
        Products.StockChanged += (_, _) => Reports.Refresh();
    }

    public string DataFolder { get; }
    public SaleViewModel Sale { get; }
    public ProductsViewModel Products { get; }
    public ReportsViewModel Reports { get; }
}
