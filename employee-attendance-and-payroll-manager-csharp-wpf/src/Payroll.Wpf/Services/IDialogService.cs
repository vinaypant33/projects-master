namespace Payroll.Wpf.Services;

/// <summary>Keeps message boxes and file pickers out of the view models.</summary>
public interface IDialogService
{
    void Info(string message);
    void Error(string message);
    bool Confirm(string message);
    string? SaveFile(string title, string defaultName, string filter);
}
