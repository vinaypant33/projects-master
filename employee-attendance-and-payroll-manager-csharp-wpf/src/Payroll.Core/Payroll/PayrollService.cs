using Payroll.Core.Attendance;
using Payroll.Core.Data;
using Payroll.Core.Models;

namespace Payroll.Core.Payroll;

public sealed record PayrollRun(PayPeriod Period, IReadOnlyList<Payslip> Payslips)
{
    public decimal TotalGross => Payslips.Sum(p => p.Gross);
    public decimal TotalDeductions => Payslips.Sum(p => p.TotalDeductions);
    public decimal TotalNet => Payslips.Sum(p => p.NetPay);
    public decimal TotalOvertime => Payslips.Sum(p => p.Earning(PayCodes.Overtime) + p.Earning(PayCodes.OffDayOvertime));
}

/// <summary>Reads employees and punches from the repositories and produces a month's payslips.</summary>
public sealed class PayrollService
{
    private readonly IEmployeeRepository _employees;
    private readonly IAttendanceRepository _attendance;
    private readonly AttendanceSummarizer _summarizer;
    private readonly PayrollCalculator _calculator;

    public PayrollService(IEmployeeRepository employees, IAttendanceRepository attendance,
        AttendanceSummarizer? summarizer = null, PayrollCalculator? calculator = null)
    {
        _employees = employees;
        _attendance = attendance;
        _summarizer = summarizer ?? new AttendanceSummarizer();
        _calculator = calculator ?? new PayrollCalculator();
    }

    public IReadOnlyList<MonthlyAttendance> AttendanceFor(PayPeriod period)
    {
        var records = _attendance.Between(period.Start, period.End);
        return Eligible(period).Select(e => _summarizer.Summarize(e, period, records)).ToList();
    }

    public PayrollRun Run(PayPeriod period)
    {
        var records = _attendance.Between(period.Start, period.End);
        var slips = Eligible(period)
            .Select(e => _calculator.Calculate(e, _summarizer.Summarize(e, period, records)))
            .ToList();
        return new PayrollRun(period, slips);
    }

    private IEnumerable<Employee> Eligible(PayPeriod period) =>
        _employees.GetAll().Where(e => e.IsActive && e.JoinDate <= period.End);
}
