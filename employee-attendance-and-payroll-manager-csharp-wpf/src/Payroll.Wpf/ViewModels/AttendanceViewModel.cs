using System.Collections.ObjectModel;
using Payroll.Core.Attendance;
using Payroll.Core.Data;
using Payroll.Core.Models;
using Payroll.Wpf.Mvvm;
using Payroll.Wpf.Services;

namespace Payroll.Wpf.ViewModels;

public sealed record AttendanceRow(Employee Employee, MonthlyAttendance Summary);

public sealed record DayRow(DayResult Day, AttendanceRecord? Record)
{
    public string In => Record?.ClockIn?.ToString("HH:mm") ?? "";
    public string Out => Record?.ClockOut?.ToString("HH:mm") ?? "";
    public decimal WorkedHours => Math.Round(Day.WorkedMinutes / 60m, 2);
    public decimal OvertimeHours => Day.OvertimeMinutes / 60m;
    public string Note => Record?.Note ?? "";
}

public sealed class AttendanceViewModel : ObservableObject
{
    private readonly IEmployeeRepository _employees;
    private readonly IAttendanceRepository _attendance;
    private readonly AttendanceSummarizer _summarizer;
    private readonly IDialogService _dialogs;
    private PayPeriod _period;
    private AttendanceRow? _selected;
    private DayRow? _selectedDay;
    private string _editIn = "", _editOut = "";
    private LeaveType _editLeave;

    public AttendanceViewModel(IEmployeeRepository employees, IAttendanceRepository attendance,
        AttendanceSummarizer summarizer, IDialogService dialogs)
    {
        _employees = employees;
        _attendance = attendance;
        _summarizer = summarizer;
        _dialogs = dialogs;
        _period = Periods[0];
        SaveDayCommand = new RelayCommand(SaveDay, () => SelectedDay is not null);
        ClearDayCommand = new RelayCommand(ClearDay, () => SelectedDay?.Record is not null);
        Refresh();
    }

    public IReadOnlyList<PayPeriod> Periods { get; } = PeriodChoices.Recent();
    public IReadOnlyList<LeaveType> LeaveTypes { get; } = Enum.GetValues<LeaveType>();
    public ObservableCollection<AttendanceRow> Rows { get; } = new();
    public ObservableCollection<DayRow> Days { get; } = new();

    public RelayCommand SaveDayCommand { get; }
    public RelayCommand ClearDayCommand { get; }

    public PayPeriod Period
    {
        get => _period;
        set { if (Set(ref _period, value)) Refresh(); }
    }

    public AttendanceRow? Selected
    {
        get => _selected;
        set { if (Set(ref _selected, value)) LoadDays(); }
    }

    public DayRow? SelectedDay
    {
        get => _selectedDay;
        set
        {
            if (!Set(ref _selectedDay, value) || value is null) return;
            EditIn = value.In;
            EditOut = value.Out;
            EditLeave = value.Record?.Leave ?? LeaveType.None;
        }
    }

    public string EditIn { get => _editIn; set => Set(ref _editIn, value); }
    public string EditOut { get => _editOut; set => Set(ref _editOut, value); }
    public LeaveType EditLeave { get => _editLeave; set => Set(ref _editLeave, value); }

    public void Refresh()
    {
        var keep = Selected?.Employee.Id;
        var records = _attendance.Between(Period.Start, Period.End);
        Rows.Clear();
        foreach (var e in _employees.GetAll().Where(e => e.IsActive && e.JoinDate <= Period.End))
            Rows.Add(new AttendanceRow(e, _summarizer.Summarize(e, Period, records)));
        Selected = Rows.FirstOrDefault(r => r.Employee.Id == keep) ?? Rows.FirstOrDefault();
        LoadDays();
    }

    private void LoadDays()
    {
        Days.Clear();
        if (Selected is null) return;
        var records = _attendance.Between(Period.Start, Period.End)
            .Where(r => r.EmployeeId == Selected.Employee.Id)
            .ToDictionary(r => r.Date);
        foreach (var d in Selected.Summary.Days)
            Days.Add(new DayRow(d, records.GetValueOrDefault(d.Date)));
    }

    private void SaveDay()
    {
        if (Selected is null || SelectedDay is null) return;
        TimeOnly? clockIn = null, clockOut = null;
        if (EditLeave == LeaveType.None)
        {
            if (!TimeOnly.TryParse(EditIn, out var i))
            {
                _dialogs.Error("Clock-in must be a time like 09:30.");
                return;
            }
            clockIn = i;
            if (!string.IsNullOrWhiteSpace(EditOut))
            {
                if (!TimeOnly.TryParse(EditOut, out var o))
                {
                    _dialogs.Error("Clock-out must be a time like 18:30, or empty.");
                    return;
                }
                clockOut = o;
            }
        }

        var date = SelectedDay.Day.Date;
        _attendance.Upsert(new AttendanceRecord
        {
            EmployeeId = Selected.Employee.Id,
            Date = date,
            ClockIn = clockIn,
            ClockOut = clockOut,
            Leave = EditLeave,
            Note = "edited",
        });
        Refresh();
        SelectedDay = Days.FirstOrDefault(d => d.Day.Date == date);
    }

    private void ClearDay()
    {
        if (Selected is null || SelectedDay is null) return;
        var date = SelectedDay.Day.Date;
        _attendance.Delete(Selected.Employee.Id, date);
        Refresh();
        SelectedDay = Days.FirstOrDefault(d => d.Day.Date == date);
    }
}
