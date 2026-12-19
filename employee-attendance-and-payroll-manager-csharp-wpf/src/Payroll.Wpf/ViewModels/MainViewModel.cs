using Payroll.Core.Attendance;
using Payroll.Core.Data;
using Payroll.Core.Payroll;
using Payroll.Wpf.Mvvm;
using Payroll.Wpf.Services;

namespace Payroll.Wpf.ViewModels;

public sealed class MainViewModel : ObservableObject
{
    public MainViewModel(JsonFileStore store, IDialogService dialogs)
    {
        DataFile = store.Path;
        var thisYear = DateTime.Today.Year;
        var holidays = HolidayCalendar.Sample(thisYear - 2, thisYear - 1, thisYear, thisYear + 1);
        var summarizer = new AttendanceSummarizer(holidays: holidays);

        Employees = new EmployeesViewModel(store, dialogs);
        Attendance = new AttendanceViewModel(store, store, summarizer, dialogs);
        Payroll = new PayrollViewModel(new PayrollService(store, store, summarizer), dialogs);

        // employee edits change who is on the attendance sheet and the payroll
        Employees.EmployeesChanged += (_, _) =>
        {
            Attendance.Refresh();
            Payroll.Run();
        };
    }

    public string DataFile { get; }
    public EmployeesViewModel Employees { get; }
    public AttendanceViewModel Attendance { get; }
    public PayrollViewModel Payroll { get; }
}
