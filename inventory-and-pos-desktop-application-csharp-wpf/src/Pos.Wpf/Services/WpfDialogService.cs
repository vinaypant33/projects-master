using System.Windows;
using Microsoft.Win32;

namespace Pos.Wpf.Services;

public sealed class WpfDialogService : IDialogService
{
    private const string Caption = "Inventory & POS";

    public void Info(string message) =>
        MessageBox.Show(message, Caption, MessageBoxButton.OK, MessageBoxImage.Information);

    public void Error(string message) =>
        MessageBox.Show(message, Caption, MessageBoxButton.OK, MessageBoxImage.Error);

    public bool Confirm(string message) =>
        MessageBox.Show(message, Caption, MessageBoxButton.YesNo, MessageBoxImage.Question) == MessageBoxResult.Yes;

    public string? SaveFile(string title, string defaultName, string filter)
    {
        var dlg = new SaveFileDialog { Title = title, FileName = defaultName, Filter = filter };
        return dlg.ShowDialog() == true ? dlg.FileName : null;
    }
}
