using System.IO;
using System.Windows;
using Pos.Core.Data;
using Pos.Core.Simulation;
using Pos.Wpf.Services;
using Pos.Wpf.ViewModels;
using Pos.Wpf.Views;

namespace Pos.Wpf;

public partial class App : Application
{
    private JournalStore? _store;

    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        var folder = e.Args.Length > 0
            ? e.Args[0]
            : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "InventoryPos", "store");

        _store = new JournalStore(folder);
        if (_store.All().Count == 0)
        {
            // first run: trade a synthetic month so the reports have something to show
            new StoreSimulator(_store).Run(DateOnly.FromDateTime(DateTime.Today).AddDays(-30), 30);
        }

        new MainWindow { DataContext = new MainViewModel(_store, new WpfDialogService()) }.Show();
    }

    protected override void OnExit(ExitEventArgs e)
    {
        _store?.Dispose();
        base.OnExit(e);
    }
}
