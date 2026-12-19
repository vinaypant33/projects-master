using System.Globalization;
using Payroll.Core.Payroll;

namespace Payroll.Core.Export;

/// <summary>Lays out payslips as PDF pages, one employee per page.</summary>
public static class PayslipPdf
{
    private const double Left = 50;
    private const double Right = SimplePdf.PageWidth - 50;

    public static byte[] Render(IEnumerable<Payslip> slips, string company = "Sample Logistics Pvt Ltd")
    {
        var pdf = new SimplePdf();
        foreach (var slip in slips) Page(pdf, slip, company);
        return pdf.ToBytes();
    }

    public static void Save(IEnumerable<Payslip> slips, string path, string company = "Sample Logistics Pvt Ltd") =>
        File.WriteAllBytes(path, Render(slips, company));

    private static void Page(SimplePdf pdf, Payslip p, string company)
    {
        pdf.AddPage();
        var y = SimplePdf.PageHeight - 60;
        pdf.Text(Left, y, company, 16, bold: true);
        pdf.TextRight(Right, y, $"Payslip {MonthName(p)}", 12, bold: true);
        y -= 12;
        pdf.Line(Left, y, Right, y, 1);

        y -= 22;
        var e = p.Employee;
        var a = p.Attendance;
        Pair(pdf, Left, y, "Employee", $"{e.Id}  {e.Name}");
        Pair(pdf, 320, y, "Department", e.Department);
        y -= 16;
        Pair(pdf, Left, y, "Designation", e.Designation);
        Pair(pdf, 320, y, "Pay type", e.PayType.ToString());
        y -= 16;
        Pair(pdf, Left, y, "Payable days", $"{Num(a.PayableDays)} of {a.CalendarDays}");
        Pair(pdf, 320, y, "Loss of pay", $"{Num(a.LossOfPayDays)} days");
        y -= 16;
        Pair(pdf, Left, y, "Present / half / leave", $"{a.PresentDays} / {a.HalfDays} / {a.PaidLeaveDays + a.UnpaidLeaveDays}");
        Pair(pdf, 320, y, "Late marks", a.LateMarks.ToString(CultureInfo.InvariantCulture));
        y -= 16;
        Pair(pdf, Left, y, "Overtime hours", Num(a.OvertimeHours));
        Pair(pdf, 320, y, "Off-day hours", Num(a.OffDayOvertimeHours));

        y -= 34;
        y = Table(pdf, y, "Earnings", p.Earnings, "Gross earnings", p.Gross);
        y -= 20;
        y = Table(pdf, y, "Deductions", p.Deductions, "Total deductions", p.TotalDeductions);

        y -= 26;
        pdf.FillRect(Left, y - 8, Right - Left, 26, 0.85);
        pdf.Text(Left + 8, y, "NET PAY", 12, bold: true);
        pdf.TextRight(Right - 8, y, "INR " + Money(p.NetPay), 12, bold: true);

        pdf.Text(Left, 50, "Computer generated payslip; no signature required.", 8);
    }

    private static double Table(SimplePdf pdf, double y, string title, IReadOnlyList<PayLine> lines, string totalLabel, decimal total)
    {
        pdf.FillRect(Left, y - 6, Right - Left, 20);
        pdf.Text(Left + 8, y, title, 11, bold: true);
        pdf.Text(260, y, "Detail", 9, bold: true);
        pdf.TextRight(Right - 8, y, "Amount", 11, bold: true);
        y -= 20;
        if (lines.Count == 0)
        {
            pdf.Text(Left + 8, y, "None", 10);
            y -= 16;
        }
        foreach (var l in lines)
        {
            pdf.Text(Left + 8, y, l.Description, 10);
            pdf.Text(260, y, l.Detail, 9);
            pdf.TextRight(Right - 8, y, Money(l.Amount), 10);
            y -= 16;
        }
        pdf.Line(Left, y + 10, Right, y + 10);
        pdf.Text(Left + 8, y - 2, totalLabel, 10, bold: true);
        pdf.TextRight(Right - 8, y - 2, Money(total), 10, bold: true);
        return y - 18;
    }

    private static void Pair(SimplePdf pdf, double x, double y, string label, string value)
    {
        pdf.Text(x, y, label, 9);
        pdf.Text(x + 110, y, value, 10, bold: true);
    }

    private static string MonthName(Payslip p) =>
        p.Period.Start.ToString("MMMM yyyy", CultureInfo.InvariantCulture);

    private static string Money(decimal v) => v.ToString("N2", CultureInfo.InvariantCulture);

    private static string Num(decimal v) => v.ToString("0.##", CultureInfo.InvariantCulture);
}
