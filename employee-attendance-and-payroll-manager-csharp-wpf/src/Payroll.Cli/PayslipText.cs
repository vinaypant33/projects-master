using System.Text;
using Payroll.Core.Payroll;

namespace Payroll.Cli;

internal static class PayslipText
{
    public static string Render(Payslip p)
    {
        var a = p.Attendance;
        var sb = new StringBuilder();
        sb.AppendLine($"PAYSLIP {p.Period}  {p.Employee.Id} {p.Employee.Name} ({p.Employee.Designation}, {p.Employee.Department})");
        sb.AppendLine($"Payable days {a.PayableDays:0.#}/{a.CalendarDays}  LOP {a.LossOfPayDays:0.#}  " +
                      $"Late marks {a.LateMarks}  OT {a.OvertimeHours:0.##} h  Off-day OT {a.OffDayOvertimeHours:0.##} h");
        sb.AppendLine();
        sb.AppendLine("Earnings");
        foreach (var l in p.Earnings) sb.AppendLine($"  {l.Description,-28} {l.Amount,12:N2}  {l.Detail}");
        sb.AppendLine($"  {"Gross",-28} {p.Gross,12:N2}");
        sb.AppendLine("Deductions");
        foreach (var l in p.Deductions) sb.AppendLine($"  {l.Description,-28} {l.Amount,12:N2}  {l.Detail}");
        sb.AppendLine($"  {"Total deductions",-28} {p.TotalDeductions,12:N2}");
        sb.AppendLine();
        sb.AppendLine($"  {"NET PAY",-28} {p.NetPay,12:N2}");
        return sb.ToString();
    }
}
