using System.Collections.ObjectModel;
using System.Globalization;
using Payroll.Core.Data;
using Payroll.Core.Models;
using Payroll.Wpf.Mvvm;
using Payroll.Wpf.Services;

namespace Payroll.Wpf.ViewModels;

public sealed class EmployeesViewModel : ObservableObject
{
    private readonly IEmployeeRepository _repo;
    private readonly IDialogService _dialogs;
    private List<Employee> _all = new();
    private Employee? _selected;
    private string _search = "";

    // editor fields (strings so half-typed numbers don't fight the binding)
    private string _id = "", _name = "", _department = "", _designation = "";
    private PayType _payType = PayType.Monthly;
    private string _basic = "", _hra = "0.40", _allowance = "", _hourly = "";
    private DateTime _joinDate = DateTime.Today;
    private bool _isActive = true;

    public EmployeesViewModel(IEmployeeRepository repo, IDialogService dialogs)
    {
        _repo = repo;
        _dialogs = dialogs;
        NewCommand = new RelayCommand(New);
        SaveCommand = new RelayCommand(Save, () => !string.IsNullOrWhiteSpace(Id) && !string.IsNullOrWhiteSpace(Name));
        DeleteCommand = new RelayCommand(Delete, () => Selected is not null);
        Reload();
    }

    public event EventHandler? EmployeesChanged;

    public ObservableCollection<Employee> Employees { get; } = new();
    public IReadOnlyList<PayType> PayTypes { get; } = Enum.GetValues<PayType>();

    public RelayCommand NewCommand { get; }
    public RelayCommand SaveCommand { get; }
    public RelayCommand DeleteCommand { get; }

    public string Search
    {
        get => _search;
        set { if (Set(ref _search, value)) ApplyFilter(); }
    }

    public Employee? Selected
    {
        get => _selected;
        set { if (Set(ref _selected, value) && value is not null) Load(value); }
    }

    public string Id { get => _id; set => Set(ref _id, value); }
    public string Name { get => _name; set => Set(ref _name, value); }
    public string Department { get => _department; set => Set(ref _department, value); }
    public string Designation { get => _designation; set => Set(ref _designation, value); }
    public PayType PayType
    {
        get => _payType;
        set { if (Set(ref _payType, value)) OnPropertyChanged(nameof(IsMonthly)); }
    }
    public bool IsMonthly => PayType == PayType.Monthly;
    public string MonthlyBasic { get => _basic; set => Set(ref _basic, value); }
    public string HraRate { get => _hra; set => Set(ref _hra, value); }
    public string FixedAllowance { get => _allowance; set => Set(ref _allowance, value); }
    public string HourlyRate { get => _hourly; set => Set(ref _hourly, value); }
    public DateTime JoinDate { get => _joinDate; set => Set(ref _joinDate, value); }
    public bool IsActive { get => _isActive; set => Set(ref _isActive, value); }

    public int Count => _all.Count;

    public void Reload()
    {
        _all = _repo.GetAll().ToList();
        ApplyFilter();
        OnPropertyChanged(nameof(Count));
    }

    private void ApplyFilter()
    {
        Employees.Clear();
        foreach (var e in _all.Where(Matches)) Employees.Add(e);
    }

    private bool Matches(Employee e) =>
        Search.Length == 0
        || e.Id.Contains(Search, StringComparison.OrdinalIgnoreCase)
        || e.Name.Contains(Search, StringComparison.OrdinalIgnoreCase)
        || e.Department.Contains(Search, StringComparison.OrdinalIgnoreCase);

    private void Load(Employee e)
    {
        Id = e.Id;
        Name = e.Name;
        Department = e.Department;
        Designation = e.Designation;
        PayType = e.PayType;
        MonthlyBasic = e.MonthlyBasic.ToString(CultureInfo.CurrentCulture);
        HraRate = e.HraRate.ToString(CultureInfo.CurrentCulture);
        FixedAllowance = e.FixedAllowance.ToString(CultureInfo.CurrentCulture);
        HourlyRate = e.HourlyRate.ToString(CultureInfo.CurrentCulture);
        JoinDate = e.JoinDate.ToDateTime(TimeOnly.MinValue);
        IsActive = e.IsActive;
    }

    private void New()
    {
        Selected = null;
        var next = _all.Select(e => int.TryParse(e.Id.TrimStart('E'), out var n) ? n : 0).DefaultIfEmpty(1000).Max() + 1;
        Id = $"E{next}";
        Name = Department = Designation = "";
        PayType = PayType.Monthly;
        MonthlyBasic = FixedAllowance = HourlyRate = "0";
        HraRate = "0.40";
        JoinDate = DateTime.Today;
        IsActive = true;
    }

    private void Save()
    {
        if (!TryDecimal(MonthlyBasic, "Monthly basic", out var basic) ||
            !TryDecimal(HraRate, "HRA rate", out var hra) ||
            !TryDecimal(FixedAllowance, "Fixed allowance", out var allowance) ||
            !TryDecimal(HourlyRate, "Hourly rate", out var hourly))
            return;

        var e = new Employee
        {
            Id = Id.Trim(),
            Name = Name.Trim(),
            Department = Department.Trim(),
            Designation = Designation.Trim(),
            PayType = PayType,
            MonthlyBasic = basic,
            HraRate = hra,
            FixedAllowance = allowance,
            HourlyRate = hourly,
            JoinDate = DateOnly.FromDateTime(JoinDate),
            IsActive = IsActive,
        };
        _repo.Upsert(e);
        Reload();
        Selected = Employees.FirstOrDefault(x => x.Id == e.Id);
        EmployeesChanged?.Invoke(this, EventArgs.Empty);
    }

    private void Delete()
    {
        if (Selected is not { } e || !_dialogs.Confirm($"Delete {e.Name} and all their attendance?")) return;
        _repo.Delete(e.Id);
        Reload();
        EmployeesChanged?.Invoke(this, EventArgs.Empty);
    }

    private bool TryDecimal(string text, string field, out decimal value)
    {
        if (decimal.TryParse(text, NumberStyles.Number, CultureInfo.CurrentCulture, out value) && value >= 0) return true;
        _dialogs.Error($"{field} must be a number of zero or more.");
        return false;
    }
}
