using System.Globalization;
using Payroll.Core.Payroll;

namespace Payroll.Core.Export;

/// <summary>Payroll register and attendance reports as CSV and Excel.</summary>
public static class PayrollReports
{
    private static readonly string[] RegisterHeader =
    {
        "Employee", "Name", "Department", "Pay type", "Payable days", "LOP days",
        "Basic", "HRA", "Allowance", "Hours pay", "Leave pay", "Overtime", "Off-day OT",
        "Gross", "PF", "Prof. tax", "TDS", "Deductions", "Net pay",
    };

    public static IEnumerable<object?[]> RegisterRows(PayrollRun run)
    {
        yield return RegisterHeader;
        foreach (var p in run.Payslips)
        {
            yield return new object?[]
            {
                p.Employee.Id, p.Employee.Name, p.Employee.Department, p.Employee.PayType.ToString(),
                p.Attendance.PayableDays, p.Attendance.LossOfPayDays,
                p.Earning(PayCodes.Basic), p.Earning(PayCodes.Hra), p.Earning(PayCodes.Allowance),
                p.Earning(PayCodes.RegularHours), p.Earning(PayCodes.LeavePay),
                p.Earning(PayCodes.Overtime), p.Earning(PayCodes.OffDayOvertime),
                p.Gross, p.Deduction(PayCodes.ProvidentFund), p.Deduction(PayCodes.ProfessionalTax),
                p.Deduction(PayCodes.IncomeTax), p.TotalDeductions, p.NetPay,
            };
        }
    }

    public static IEnumerable<object?[]> AttendanceRows(PayrollRun run)
    {
        yield return new object?[]
        {
            "Employee", "Name", "Working days", "Present", "Half days", "Paid leave", "Unpaid leave",
            "Absent", "Missing punch", "Late marks", "Worked hours", "OT hours", "Off-day OT hours", "LOP days",
        };
        foreach (var p in run.Payslips)
        {
            var a = p.Attendance;
            yield return new object?[]
            {
                p.Employee.Id, p.Employee.Name, a.WorkingDays, a.PresentDays, a.HalfDays, a.PaidLeaveDays,
                a.UnpaidLeaveDays, a.AbsentDays, a.MissingPunchDays, a.LateMarks,
                Math.Round(a.WorkedHours, 2), a.OvertimeHours, a.OffDayOvertimeHours, a.LossOfPayDays,
            };
        }
    }

    public static IEnumerable<object?[]> DepartmentRows(PayrollRun run)
    {
        yield return new object?[] { "Department", "Headcount", "Gross", "Overtime", "Deductions", "Net pay" };
        foreach (var g in run.Payslips.GroupBy(p => p.Employee.Department).OrderBy(g => g.Key))
        {
            yield return new object?[]
            {
                g.Key, g.Count(), g.Sum(p => p.Gross),
                g.Sum(p => p.Earning(PayCodes.Overtime) + p.Earning(PayCodes.OffDayOvertime)),
                g.Sum(p => p.TotalDeductions), g.Sum(p => p.NetPay),
            };
        }
        yield return new object?[] { "Total", run.Payslips.Count, run.TotalGross, run.TotalOvertime, run.TotalDeductions, run.TotalNet };
    }

    public static void WriteXlsx(PayrollRun run, string path) =>
        new XlsxWorkbook()
            .AddSheet("Register", RegisterRows(run))
            .AddSheet("Attendance", AttendanceRows(run))
            .AddSheet("By department", DepartmentRows(run))
            .Save(path);

    public static void WriteCsv(IEnumerable<object?[]> rows, TextWriter writer)
    {
        foreach (var row in rows)
            writer.WriteLine(string.Join(",", row.Select(CsvField)));
    }

    public static void WriteCsv(PayrollRun run, string path)
    {
        using var w = new StreamWriter(path);
        WriteCsv(RegisterRows(run), w);
    }

    private static string CsvField(object? value)
    {
        var s = value switch
        {
            null => "",
            decimal m => m.ToString("0.00", CultureInfo.InvariantCulture),
            IFormattable f => f.ToString(null, CultureInfo.InvariantCulture),
            _ => value.ToString() ?? "",
        };
        return s.IndexOfAny(new[] { ',', '"', '\n', '\r' }) >= 0 ? "\"" + s.Replace("\"", "\"\"") + "\"" : s;
    }
}
