using Payroll.Core.Attendance;
using Payroll.Core.Models;

namespace Payroll.Core.Payroll;

public sealed class PayrollCalculator
{
    private readonly PayPolicy _policy;
    private readonly DeductionCalculator _deductions;

    public PayrollCalculator(PayPolicy? policy = null, StatutoryRules? rules = null)
    {
        _policy = policy ?? PayPolicy.Default;
        _deductions = new DeductionCalculator(rules);
    }

    public PayPolicy Policy => _policy;

    public Payslip Calculate(Employee employee, MonthlyAttendance attendance)
    {
        if (attendance.EmployeeId != employee.Id)
            throw new ArgumentException("Attendance belongs to a different employee.", nameof(attendance));

        var earnings = employee.PayType == PayType.Monthly
            ? MonthlyEarnings(employee, attendance)
            : HourlyEarnings(employee, attendance);

        var slip = new Payslip
        {
            Employee = employee,
            Period = attendance.Period,
            Attendance = attendance,
            Earnings = earnings.Where(l => l.Amount != 0).ToList(),
        };
        return slip with { Deductions = _deductions.For(slip) };
    }

    /// <summary>Hourly overtime base for a salaried employee.</summary>
    public decimal SalariedHourlyRate(Employee e) =>
        e.MonthlyBasic / (_policy.OvertimeBaseDays * _policy.StandardHours);

    private List<PayLine> MonthlyEarnings(Employee e, MonthlyAttendance a)
    {
        var factor = a.CalendarDays == 0 ? 0m : a.PayableDays / a.CalendarDays;
        var days = $"{a.PayableDays:0.#}/{a.CalendarDays} days";
        var rate = SalariedHourlyRate(e);
        var lines = new List<PayLine>
        {
            new(PayCodes.Basic, "Basic salary", Money(e.MonthlyBasic * factor), days),
            new(PayCodes.Hra, "House rent allowance", Money(e.MonthlyBasic * e.HraRate * factor), days),
            new(PayCodes.Allowance, "Fixed allowance", Money(e.FixedAllowance * factor), days),
        };
        lines.AddRange(OvertimeLines(rate, a));
        return lines;
    }

    private List<PayLine> HourlyEarnings(Employee e, MonthlyAttendance a)
    {
        var regularMinutes = a.WorkedMinutes - a.OvertimeMinutes - a.OffDayOvertimeMinutes;
        var regularHours = regularMinutes / 60m;
        var leaveHours = a.PaidLeaveDays * _policy.StandardHours;
        var lines = new List<PayLine>
        {
            new(PayCodes.RegularHours, "Regular hours", Money(regularHours * e.HourlyRate),
                $"{regularHours:0.##} h x {e.HourlyRate:0.##}"),
            new(PayCodes.LeavePay, "Paid leave", Money(leaveHours * e.HourlyRate),
                $"{a.PaidLeaveDays} days"),
        };
        lines.AddRange(OvertimeLines(e.HourlyRate, a));
        return lines;
    }

    private IEnumerable<PayLine> OvertimeLines(decimal hourlyRate, MonthlyAttendance a)
    {
        yield return new PayLine(PayCodes.Overtime, "Overtime",
            Money(a.OvertimeHours * hourlyRate * _policy.OvertimeMultiplier),
            $"{a.OvertimeHours:0.##} h x {_policy.OvertimeMultiplier}");
        yield return new PayLine(PayCodes.OffDayOvertime, "Weekly off / holiday work",
            Money(a.OffDayOvertimeHours * hourlyRate * _policy.OffDayOvertimeMultiplier),
            $"{a.OffDayOvertimeHours:0.##} h x {_policy.OffDayOvertimeMultiplier}");
    }

    internal static decimal Money(decimal value) => Math.Round(value, 2, MidpointRounding.AwayFromZero);
}
