using System.IO.Compression;
using Payroll.Core.Attendance;
using Payroll.Core.Data;
using Payroll.Core.Export;
using Payroll.Core.Payroll;

namespace Payroll.Core.Tests;

public class ExportTests
{
    internal static PayrollRun SmallRun()
    {
        var store = new InMemoryStore();
        store.Upsert(MonthlyAttendanceTests.Staff() with { Name = "Rao, Meera" });
        store.UpsertMany(MonthlyAttendanceTests.PerfectMonth(MonthlyAttendanceTests.July));
        return new PayrollService(store, store).Run(MonthlyAttendanceTests.July);
    }

    [Fact]
    public void Csv_quotes_fields_with_commas_and_uses_invariant_numbers()
    {
        var sw = new StringWriter();
        PayrollReports.WriteCsv(PayrollReports.RegisterRows(SmallRun()), sw);
        var lines = sw.ToString().TrimEnd().Split(Environment.NewLine);
        Assert.Equal(2, lines.Length);
        Assert.StartsWith("Employee,Name,Department", lines[0]);
        Assert.Contains("\"Rao, Meera\"", lines[1]);
        Assert.EndsWith(",43000.00", lines[1]);
    }

    [Fact]
    public void Xlsx_contains_three_sheets_with_numbers_as_numbers()
    {
        using var ms = new MemoryStream();
        new XlsxWorkbook()
            .AddSheet("Register", PayrollReports.RegisterRows(SmallRun()))
            .AddSheet("Attendance", PayrollReports.AttendanceRows(SmallRun()))
            .AddSheet("By department", PayrollReports.DepartmentRows(SmallRun()))
            .Save(ms);

        ms.Position = 0;
        using var zip = new ZipArchive(ms);
        Assert.NotNull(zip.GetEntry("xl/workbook.xml"));
        Assert.NotNull(zip.GetEntry("xl/worksheets/sheet3.xml"));
        using var reader = new StreamReader(zip.GetEntry("xl/worksheets/sheet1.xml")!.Open());
        var sheet = reader.ReadToEnd();
        Assert.Contains("<t>Rao, Meera</t>", sheet);
        Assert.Contains("<v>43000.00</v>", sheet);
    }

    [Theory]
    [InlineData(0, "A")]
    [InlineData(25, "Z")]
    [InlineData(26, "AA")]
    [InlineData(18, "S")]
    [InlineData(701, "ZZ")]
    public void Column_names(int index, string expected) => Assert.Equal(expected, XlsxWorkbook.ColumnName(index));
}
