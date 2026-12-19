using Payroll.Core.Attendance;
using Payroll.Core.Models;

namespace Payroll.Core.Tests;

public class AttendanceCalculatorTests
{
    private static readonly DateOnly Monday = new(2025, 7, 7);
    private static readonly DateOnly Saturday = new(2025, 7, 12);
    private readonly AttendanceCalculator _calc = new();

    private static AttendanceRecord Punch(DateOnly d, int inH, int inM, int outH, int outM) => new()
    {
        EmployeeId = "E1",
        Date = d,
        ClockIn = new TimeOnly(inH, inM),
        ClockOut = new TimeOnly(outH, outM),
    };

    [Fact]
    public void Standard_day_is_present_with_no_late_or_overtime()
    {
        var r = _calc.Evaluate(Monday, Punch(Monday, 9, 30, 18, 30));
        Assert.Equal(DayStatus.Present, r.Status);
        Assert.Equal(480, r.WorkedMinutes); // 9h minus the 1h break
        Assert.Equal(0, r.LateMinutes);
        Assert.Equal(0, r.OvertimeMinutes);
    }

    [Theory]
    [InlineData(9, 38, 0)]   // inside the 10 minute grace
    [InlineData(9, 40, 0)]   // exactly at the grace limit
    [InlineData(9, 45, 15)]  // late counts from shift start
    [InlineData(8, 50, 0)]   // early
    public void Late_minutes_respect_grace_period(int h, int m, int expectedLate)
    {
        var r = _calc.Evaluate(Monday, Punch(Monday, h, m, 18, 45));
        Assert.Equal(expectedLate, r.LateMinutes);
        Assert.Equal(expectedLate > 0, r.IsLate);
    }

    [Fact]
    public void Overtime_is_rounded_down_to_whole_blocks()
    {
        // 9:30 -> 19:52 = 622 min - 60 break = 562 worked, 82 over 8h -> 75
        var r = _calc.Evaluate(Monday, Punch(Monday, 9, 30, 19, 52));
        Assert.Equal(562, r.WorkedMinutes);
        Assert.Equal(75, r.OvertimeMinutes);
    }

    [Fact]
    public void Short_day_without_break_is_half_day()
    {
        var r = _calc.Evaluate(Monday, Punch(Monday, 9, 30, 14, 0));
        Assert.Equal(270, r.WorkedMinutes); // under 5h: no break deducted
        Assert.Equal(DayStatus.HalfDay, r.Status);
    }

    [Fact]
    public void Very_short_day_counts_as_absent()
    {
        var r = _calc.Evaluate(Monday, Punch(Monday, 9, 30, 12, 0));
        Assert.Equal(DayStatus.Absent, r.Status);
    }

    [Fact]
    public void Missing_clock_out_is_flagged()
    {
        var rec = new AttendanceRecord { EmployeeId = "E1", Date = Monday, ClockIn = new TimeOnly(9, 30) };
        Assert.Equal(DayStatus.MissingPunch, _calc.Evaluate(Monday, rec).Status);
    }

    [Fact]
    public void Night_shift_past_midnight_is_measured_correctly()
    {
        Assert.Equal(420, _calc.WorkedMinutes(new TimeOnly(22, 0), new TimeOnly(6, 0)));
    }

    [Fact]
    public void All_work_on_a_weekly_off_is_overtime()
    {
        var r = _calc.Evaluate(Saturday, Punch(Saturday, 10, 0, 14, 0));
        Assert.Equal(DayStatus.WeeklyOff, r.Status);
        Assert.Equal(240, r.WorkedMinutes);
        Assert.Equal(240, r.OvertimeMinutes);
    }

    [Fact]
    public void No_record_on_working_day_is_absent_and_on_holiday_is_holiday()
    {
        Assert.Equal(DayStatus.Absent, _calc.Evaluate(Monday, null).Status);
        Assert.Equal(DayStatus.Holiday, _calc.Evaluate(Monday, null, isHoliday: true).Status);
        Assert.Equal(DayStatus.WeeklyOff, _calc.Evaluate(Saturday, null).Status);
    }

    [Theory]
    [InlineData(LeaveType.Paid, DayStatus.PaidLeave)]
    [InlineData(LeaveType.Unpaid, DayStatus.UnpaidLeave)]
    public void Leave_days_map_to_leave_status(LeaveType leave, DayStatus expected)
    {
        var rec = new AttendanceRecord { EmployeeId = "E1", Date = Monday, Leave = leave };
        Assert.Equal(expected, _calc.Evaluate(Monday, rec).Status);
    }
}
