using Payroll.Core.Attendance;
using Payroll.Core.Data;
using Payroll.Core.Models;
using Payroll.Core.Payroll;
using Payroll.Core.Seed;

namespace Payroll.Core.Tests;

public sealed class StoreAndServiceTests : IDisposable
{
    private readonly string _dir = Path.Combine(Path.GetTempPath(), "payroll-tests-" + Guid.NewGuid().ToString("N"));

    public void Dispose()
    {
        if (Directory.Exists(_dir)) Directory.Delete(_dir, recursive: true);
    }

    [Fact]
    public void Json_store_round_trips_employees_and_attendance()
    {
        var path = Path.Combine(_dir, "data.json");
        var store = new JsonFileStore(path);
        store.Upsert(MonthlyAttendanceTests.Staff());
        store.UpsertMany(MonthlyAttendanceTests.PerfectMonth(MonthlyAttendanceTests.July));
        store.Upsert(new AttendanceRecord { EmployeeId = "E1", Date = new(2025, 7, 1), Leave = LeaveType.Paid });

        var reopened = new JsonFileStore(path);
        Assert.Equal(30_000m, reopened.Get("E1")!.MonthlyBasic);
        var july = reopened.Between(new(2025, 7, 1), new(2025, 7, 31));
        Assert.Equal(23, july.Count);
        Assert.Equal(LeaveType.Paid, july.Single(r => r.Date.Day == 1).Leave);
    }

    [Fact]
    public void Deleting_an_employee_removes_their_attendance()
    {
        var store = new InMemoryStore();
        store.Upsert(MonthlyAttendanceTests.Staff());
        store.UpsertMany(MonthlyAttendanceTests.PerfectMonth(MonthlyAttendanceTests.July));
        Assert.True(store.Delete("E1"));
        Assert.Empty(store.Between(new(2025, 7, 1), new(2025, 7, 31)));
    }

    [Fact]
    public void Leave_with_punches_is_rejected()
    {
        var store = new InMemoryStore();
        Assert.Throws<ArgumentException>(() => store.Upsert(new AttendanceRecord
        {
            EmployeeId = "E1", Date = new(2025, 7, 1), Leave = LeaveType.Paid, ClockIn = new(9, 0),
        }));
    }

    private static PayrollRun SampleRun(int seed)
    {
        var period = new PayPeriod(2025, 8);
        var holidays = HolidayCalendar.Sample(2025);
        var data = new SampleData(seed);
        var store = new InMemoryStore();
        foreach (var e in data.Employees()) store.Upsert(e);
        store.UpsertMany(data.Attendance(store.GetAll(), period.Start, period.End, holidays.Dates));
        var service = new PayrollService(store, store, new AttendanceSummarizer(holidays: holidays));
        return service.Run(period);
    }

    [Fact]
    public void Sample_payroll_is_deterministic_and_balanced()
    {
        var a = SampleRun(42);
        var b = SampleRun(42);
        Assert.Equal(24, a.Payslips.Count);
        Assert.Equal(a.TotalNet, b.TotalNet);
        Assert.Equal(a.TotalGross - a.TotalDeductions, a.TotalNet);
        Assert.All(a.Payslips, p => Assert.True(p.NetPay > 0, p.Employee.Id));
        // the 15th of August is a holiday, so it is never a loss-of-pay day
        Assert.All(a.Payslips, p => Assert.Equal(DayStatus.Holiday,
            p.Attendance.Days.Single(d => d.Date == new DateOnly(2025, 8, 15)).Status));
    }
}
