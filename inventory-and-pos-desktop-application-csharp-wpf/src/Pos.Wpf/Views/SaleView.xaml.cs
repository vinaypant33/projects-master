using System.Windows.Controls;
using System.Windows.Input;
using Pos.Wpf.ViewModels;

namespace Pos.Wpf.Views;

public partial class SaleView : UserControl
{
    public SaleView()
    {
        InitializeComponent();
        Loaded += (_, _) => ScanBox.Focus();
    }

    // view-only glue: double-clicking a search result adds it, then focus returns to the scan box
    private void MatchList_MouseDoubleClick(object sender, MouseButtonEventArgs e)
    {
        if (DataContext is SaleViewModel vm && MatchList.SelectedItem is { } product)
            vm.AddCommand.Execute(product);
        ScanBox.Focus();
    }
}
