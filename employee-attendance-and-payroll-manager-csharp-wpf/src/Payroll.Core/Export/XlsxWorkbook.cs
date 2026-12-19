using System.Globalization;
using System.IO.Compression;
using System.Security;
using System.Text;

namespace Payroll.Core.Export;

/// <summary>
/// Writes a minimal Office Open XML (.xlsx) workbook with no third-party
/// packages: strings as inline strings, numbers as numbers, a bold header row
/// and a two-decimal number format. Excel, LibreOffice and Google Sheets open it.
/// </summary>
public sealed class XlsxWorkbook
{
    private readonly List<(string Name, List<object?[]> Rows)> _sheets = new();

    public XlsxWorkbook AddSheet(string name, IEnumerable<object?[]> rows)
    {
        if (name.Length is 0 or > 31) throw new ArgumentException("Sheet names must be 1-31 characters.", nameof(name));
        _sheets.Add((name, rows.ToList()));
        return this;
    }

    public void Save(string path)
    {
        using var fs = File.Create(path);
        Save(fs);
    }

    public void Save(Stream stream)
    {
        if (_sheets.Count == 0) throw new InvalidOperationException("A workbook needs at least one sheet.");
        using var zip = new ZipArchive(stream, ZipArchiveMode.Create, leaveOpen: true);
        Write(zip, "[Content_Types].xml", ContentTypes());
        Write(zip, "_rels/.rels",
            Xml("""<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>"""));
        Write(zip, "xl/workbook.xml", WorkbookXml());
        Write(zip, "xl/_rels/workbook.xml.rels", WorkbookRels());
        Write(zip, "xl/styles.xml", Styles);
        for (var i = 0; i < _sheets.Count; i++)
            Write(zip, $"xl/worksheets/sheet{i + 1}.xml", SheetXml(_sheets[i].Rows));
    }

    private string ContentTypes()
    {
        var sb = new StringBuilder("""<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>""");
        for (var i = 1; i <= _sheets.Count; i++)
            sb.Append($"""<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>""");
        return Xml(sb.Append("</Types>").ToString());
    }

    private string WorkbookXml()
    {
        var sb = new StringBuilder("""<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>""");
        for (var i = 0; i < _sheets.Count; i++)
            sb.Append($"""<sheet name="{Esc(_sheets[i].Name)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>""");
        return Xml(sb.Append("</sheets></workbook>").ToString());
    }

    private string WorkbookRels()
    {
        var sb = new StringBuilder("""<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">""");
        for (var i = 0; i < _sheets.Count; i++)
            sb.Append($"""<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>""");
        sb.Append($"""<Relationship Id="rId{_sheets.Count + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>""");
        return Xml(sb.Append("</Relationships>").ToString());
    }

    // style 0 = default, 1 = bold header, 2 = #,##0.00
    private static readonly string Styles = Xml("""<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="3"><xf/><xf fontId="1" applyFont="1"/><xf numFmtId="4" applyNumberFormat="1"/></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>""");

    private static string SheetXml(List<object?[]> rows)
    {
        var sb = new StringBuilder("""<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>""");
        for (var r = 0; r < rows.Count; r++)
        {
            sb.Append($"<row r=\"{r + 1}\">");
            for (var c = 0; c < rows[r].Length; c++)
            {
                var cellRef = ColumnName(c) + (r + 1);
                switch (rows[r][c])
                {
                    case null:
                        break;
                    case decimal or double or float or int or long:
                        var style = rows[r][c] is decimal or double or float ? " s=\"2\"" : "";
                        var num = Convert.ToString(rows[r][c], CultureInfo.InvariantCulture);
                        sb.Append($"<c r=\"{cellRef}\"{style}><v>{num}</v></c>");
                        break;
                    default:
                        var header = r == 0 ? " s=\"1\"" : "";
                        sb.Append($"<c r=\"{cellRef}\" t=\"inlineStr\"{header}><is><t>{Esc(Convert.ToString(rows[r][c], CultureInfo.InvariantCulture) ?? "")}</t></is></c>");
                        break;
                }
            }
            sb.Append("</row>");
        }
        return Xml(sb.Append("</sheetData></worksheet>").ToString());
    }

    public static string ColumnName(int index)
    {
        var name = "";
        for (var n = index + 1; n > 0; n = (n - 1) / 26) name = (char)('A' + (n - 1) % 26) + name;
        return name;
    }

    private static string Xml(string body) => "<?xml version=\"1.0\" encoding=\"UTF-8\" standalone=\"yes\"?>" + body;

    private static string Esc(string s) => SecurityElement.Escape(s) ?? "";

    private static void Write(ZipArchive zip, string name, string content)
    {
        using var w = new StreamWriter(zip.CreateEntry(name, CompressionLevel.Optimal).Open(), new UTF8Encoding(false));
        w.Write(content);
    }
}
