using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;

namespace Pos.Wpf.Mvvm;

public abstract class ObservableObject : INotifyPropertyChanged
{
    public event PropertyChangedEventHandler? PropertyChanged;

    protected void OnPropertyChanged([CallerMemberName] string? name = null)
    {
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
        // Button enablement depends on view-model state, which can change without any
        // keyboard or mouse input (a barcode scanner wedge, a sale completing).
        CommandManager.InvalidateRequerySuggested();
    }

    protected bool Set<T>(ref T field, T value, [CallerMemberName] string? name = null)
    {
        if (EqualityComparer<T>.Default.Equals(field, value)) return false;
        field = value;
        OnPropertyChanged(name);
        return true;
    }
}
