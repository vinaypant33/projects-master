using Payroll.Core.Attendance;
using Payroll.Core.Models;

namespace Payroll.Core.Payroll;

public sealed record PayLine(string Code, string Description, decimal Amount, string Detail = "");

public sealed record Payslip
{
    public required Employee Employee { get; init; }
    public PayPeriod Period { get; init; }
    public required MonthlyAttendance Attendance { get; init; }
    public IReadOnlyList<PayLine> Earnings { get; init; } = Array.Empty<PayLine>();
    public IReadOnlyList<PayLine> Deductions { get; init; } = Array.Empty<PayLine>();

    public decimal Gross => Earnings.Sum(l => l.Amount);
    public decimal TotalDeductions => Deductions.Sum(l => l.Amount);
    public decimal NetPay => Gross - TotalDeductions;

    public decimal Earning(string code) => Earnings.Where(l => l.Code == code).Sum(l => l.Amount);
    public decimal Deduction(string code) => Deductions.Where(l => l.Code == code).Sum(l => l.Amount);
}

public static class PayCodes
{
    public const string Basic = "BASIC";
    public const string Hra = "HRA";
    public const string Allowance = "ALLOW";
    public const string RegularHours = "HOURS";
    public const string LeavePay = "LEAVE";
    public const string Overtime = "OT";
    public const string OffDayOvertime = "OT_OFF";
    public const string ProvidentFund = "PF";
    public const string ProfessionalTax = "PT";
    public const string IncomeTax = "TDS";
}
