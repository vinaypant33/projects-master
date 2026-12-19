using Payroll.Core.Attendance;
using Payroll.Core.Models;

namespace Payroll.Core.Tests;

public class MonthlyAttendanceTests
{
    internal static readonly PayPeriod July = new(2025, 7); // 31 days, 23 weekdays

    internal static Employee Staff(string id = "E1", DateOnly? joined = null) => new()
    {
        Id = id,
        Name = "Test",
        MonthlyBasic = 30_000m,
        HraRate = 0.40m,
        FixedAllowance = 3_000m,
        JoinDate = joined ?? new DateOnly(2020, 1, 1),
    };

    /// <summary>A full on-time day for every weekday in the period.</summary>
    internal static List<AttendanceRecord> PerfectMonth(PayPeriod p, string id = "E1") =>
        p.Dates().Where(d => d.DayOfWeek is not DayOfWeek.Saturday and not DayOfWeek.Sunday)
            .Select(d => new AttendanceRecord
            {
                EmployeeId = id, Date = d, ClockIn = new TimeOnly(9, 25), ClockOut = new TimeOnly(18, 30),
            }).ToList();

    private static void Replace(List<AttendanceRecord> list, AttendanceRecord r)
    {
        list.RemoveAll(x => x.Date == r.Date);
        list.Add(r);
    }

    [Fact]
    public void Perfect_month_has_no_loss_of_pay()
    {
        var m = new AttendanceSummarizer().Summarize(Staff(), July, PerfectMonth(July));
        Assert.Equal(31, m.CalendarDays);
        Assert.Equal(23, m.WorkingDays);
        Assert.Equal(23, m.PresentDays);
        Assert.Equal(0m, m.LossOfPayDays);
        Assert.Equal(31m, m.PayableDays);
    }

    /// <summary>The scenario used in docs/payroll-rules.md.</summary>
    internal static List<AttendanceRecord> DocumentedMonth()
    {
        var recs = PerfectMonth(July);
        Replace(recs, new AttendanceRecord { EmployeeId = "E1", Date = new(2025, 7, 1), Leave = LeaveType.Unpaid });
        recs.RemoveAll(r => r.Date == new DateOnly(2025, 7, 2)); // absent, no record
        Replace(recs, new AttendanceRecord { EmployeeId = "E1", Date = new(2025, 7, 3), Leave = LeaveType.Paid });
        foreach (var day in new[] { 7, 8 }) // two half days
            Replace(recs, new AttendanceRecord
            {
                EmployeeId = "E1", Date = new(2025, 7, day), ClockIn = new(9, 30), ClockOut = new(14, 0),
            });
        foreach (var day in new[] { 9, 10, 11, 14 }) // four late marks
            Replace(recs, new AttendanceRecord
            {
                EmployeeId = "E1", Date = new(2025, 7, day), ClockIn = new(10, 0), ClockOut = new(19, 0),
            });
        return recs;
    }

    [Fact]
    public void Absences_half_days_and_late_marks_add_up_to_loss_of_pay()
    {
        var m = new AttendanceSummarizer().Summarize(Staff(), July, DocumentedMonth());

        Assert.Equal(1, m.UnpaidLeaveDays);
        Assert.Equal(1, m.AbsentDays);
        Assert.Equal(1, m.PaidLeaveDays);
        Assert.Equal(2, m.HalfDays);
        Assert.Equal(4, m.LateMarks);
        // 1 unpaid + 1 absent + 2 x 0.5 half days + 0.5 for the first three late marks
        Assert.Equal(3.5m, m.LossOfPayDays);
        Assert.Equal(27.5m, m.PayableDays);
    }

    [Fact]
    public void Days_before_joining_are_unpaid()
    {
        var m = new AttendanceSummarizer().Summarize(Staff(joined: new(2025, 7, 16)), July, PerfectMonth(July));
        Assert.Equal(15, m.DaysBeforeJoining);
        Assert.Equal(16m, m.PayableDays);
    }

    [Fact]
    public void Holidays_are_paid_and_work_on_them_is_off_day_overtime()
    {
        var holidays = new HolidayCalendar().Add(new(2025, 7, 15), "Test holiday");
        var recs = PerfectMonth(July); // includes a full day on the 15th
        var m = new AttendanceSummarizer(holidays: holidays).Summarize(Staff(), July, recs);
        Assert.Equal(22, m.WorkingDays);
        Assert.Equal(0m, m.LossOfPayDays);
        Assert.Equal(540 - 60, m.OffDayOvertimeMinutes);
    }

    [Fact]
    public void Later_correction_for_the_same_day_wins()
    {
        var recs = PerfectMonth(July);
        recs.Add(new AttendanceRecord { EmployeeId = "E1", Date = new(2025, 7, 1), Leave = LeaveType.Unpaid });
        var m = new AttendanceSummarizer().Summarize(Staff(), July, recs);
        Assert.Equal(1, m.UnpaidLeaveDays);
    }

    [Fact]
    public void Period_parses_and_rolls_over_the_year()
    {
        Assert.Equal(new PayPeriod(2025, 12), PayPeriod.Parse("2025-12"));
        Assert.Equal(new PayPeriod(2026, 1), PayPeriod.Parse("2025-12").Next());
        Assert.Throws<FormatException>(() => PayPeriod.Parse("2025-13"));
    }
}
