using System.Text;
using System.Text.RegularExpressions;
using Payroll.Core.Export;

namespace Payroll.Core.Tests;

public class PdfTests
{
    [Fact]
    public void Payslip_pdf_has_a_page_per_employee_and_valid_xref()
    {
        var run = ExportTests.SmallRun();
        var bytes = PayslipPdf.Render(run.Payslips.Concat(run.Payslips));
        var text = Encoding.Latin1.GetString(bytes);

        Assert.StartsWith("%PDF-1.4", text);
        Assert.EndsWith("%%EOF\n", text);
        Assert.Contains("/Count 2", text);
        Assert.Contains("(E1  Rao, Meera)", text);
        Assert.Contains("(INR 43,000.00)", text);

        // every xref entry must point at the start of its "N 0 obj" line
        var startxref = int.Parse(Regex.Match(text, @"startxref\n(\d+)").Groups[1].Value);
        Assert.StartsWith("xref", text[startxref..]);
        var entries = Regex.Matches(text[startxref..], @"(\d{10}) 00000 n");
        Assert.NotEmpty(entries);
        for (var i = 0; i < entries.Count; i++)
        {
            var offset = int.Parse(entries[i].Groups[1].Value);
            Assert.StartsWith($"{i + 1} 0 obj", text[offset..]);
        }
    }

    [Fact]
    public void Text_is_escaped()
    {
        var pdf = new SimplePdf().AddPage().Text(10, 10, @"a (b) \ c");
        Assert.Contains(@"(a \(b\) \\ c) Tj", Encoding.Latin1.GetString(pdf.ToBytes()));
    }

    [Fact]
    public void Digits_have_fixed_width_for_right_alignment()
    {
        Assert.Equal(SimplePdf.TextWidth("1,234.50", 10), SimplePdf.TextWidth("9,999.99", 10));
    }
}
