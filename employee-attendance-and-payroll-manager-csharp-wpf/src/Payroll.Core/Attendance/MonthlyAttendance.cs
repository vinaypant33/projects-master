using Payroll.Core.Models;

namespace Payroll.Core.Attendance;

/// <summary>One employee's attendance for one pay period, with the loss-of-pay days it implies.</summary>
public sealed record MonthlyAttendance
{
    public required string EmployeeId { get; init; }
    public PayPeriod Period { get; init; }
    public int CalendarDays { get; init; }
    public int WorkingDays { get; init; }
    public int PresentDays { get; init; }
    public int HalfDays { get; init; }
    public int PaidLeaveDays { get; init; }
    public int UnpaidLeaveDays { get; init; }
    public int AbsentDays { get; init; }
    public int MissingPunchDays { get; init; }
    public int DaysBeforeJoining { get; init; }
    public int LateMarks { get; init; }
    public int WorkedMinutes { get; init; }
    public int OvertimeMinutes { get; init; }
    public int OffDayOvertimeMinutes { get; init; }
    public decimal LossOfPayDays { get; init; }
    public decimal PayableDays => CalendarDays - LossOfPayDays;
    public IReadOnlyList<DayResult> Days { get; init; } = Array.Empty<DayResult>();

    public decimal WorkedHours => WorkedMinutes / 60m;
    public decimal OvertimeHours => OvertimeMinutes / 60m;
    public decimal OffDayOvertimeHours => OffDayOvertimeMinutes / 60m;
}

public sealed class AttendanceSummarizer
{
    private readonly AttendanceCalculator _calc;
    private readonly HolidayCalendar _holidays;

    public AttendanceSummarizer(AttendanceCalculator? calc = null, HolidayCalendar? holidays = null)
    {
        _calc = calc ?? new AttendanceCalculator();
        _holidays = holidays ?? new HolidayCalendar();
    }

    public MonthlyAttendance Summarize(Employee employee, PayPeriod period, IEnumerable<AttendanceRecord> records)
    {
        var byDate = records
            .Where(r => r.EmployeeId == employee.Id && r.Date >= period.Start && r.Date <= period.End)
            .GroupBy(r => r.Date)
            .ToDictionary(g => g.Key, g => g.Last()); // a later correction wins

        var days = new List<DayResult>();
        int beforeJoining = 0;
        foreach (var date in period.Dates())
        {
            if (date < employee.JoinDate)
            {
                beforeJoining++;
                continue;
            }
            byDate.TryGetValue(date, out var rec);
            days.Add(_calc.Evaluate(date, rec, _holidays.IsHoliday(date)));
        }

        int Count(DayStatus s) => days.Count(d => d.Status == s);
        var half = Count(DayStatus.HalfDay);
        var missing = Count(DayStatus.MissingPunch);
        var absent = Count(DayStatus.Absent);
        var unpaid = Count(DayStatus.UnpaidLeave);
        var late = days.Count(d => d.IsLate);
        var perHalf = _calc.Shift.LateMarksPerHalfDay;
        var latePenaltyDays = perHalf > 0 ? 0.5m * (late / perHalf) : 0m;

        return new MonthlyAttendance
        {
            EmployeeId = employee.Id,
            Period = period,
            CalendarDays = period.CalendarDays,
            WorkingDays = days.Count(d => !d.IsOffDay),
            PresentDays = Count(DayStatus.Present),
            HalfDays = half,
            PaidLeaveDays = Count(DayStatus.PaidLeave),
            UnpaidLeaveDays = unpaid,
            AbsentDays = absent,
            MissingPunchDays = missing,
            DaysBeforeJoining = beforeJoining,
            LateMarks = late,
            WorkedMinutes = days.Sum(d => d.WorkedMinutes),
            OvertimeMinutes = days.Where(d => !d.IsOffDay).Sum(d => d.OvertimeMinutes),
            OffDayOvertimeMinutes = days.Where(d => d.IsOffDay).Sum(d => d.OvertimeMinutes),
            LossOfPayDays = beforeJoining + absent + unpaid + 0.5m * (half + missing) + latePenaltyDays,
            Days = days,
        };
    }
}
