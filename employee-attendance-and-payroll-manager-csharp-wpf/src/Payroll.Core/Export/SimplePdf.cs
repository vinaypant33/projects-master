using System.Globalization;
using System.Text;

namespace Payroll.Core.Export;

/// <summary>
/// A tiny PDF 1.4 writer: A4 pages, the built-in Helvetica fonts, text, lines
/// and filled rectangles. Enough for payslips without a PDF library.
/// Coordinates are in points from the bottom-left corner.
/// </summary>
public sealed class SimplePdf
{
    public const double PageWidth = 595.28;
    public const double PageHeight = 841.89;

    private readonly List<StringBuilder> _pages = new();
    private StringBuilder Current => _pages.Count > 0 ? _pages[^1] : throw new InvalidOperationException("Call AddPage first.");

    public int PageCount => _pages.Count;

    public SimplePdf AddPage()
    {
        _pages.Add(new StringBuilder());
        return this;
    }

    public SimplePdf Text(double x, double y, string text, double size = 10, bool bold = false)
    {
        Current.Append(Inv($"BT /{(bold ? "F2" : "F1")} {size:0.##} Tf {x:0.##} {y:0.##} Td ({Escape(text)}) Tj ET\n"));
        return this;
    }

    public SimplePdf TextRight(double right, double y, string text, double size = 10, bool bold = false) =>
        Text(right - TextWidth(text, size, bold), y, text, size, bold);

    public SimplePdf Line(double x1, double y1, double x2, double y2, double width = 0.5)
    {
        Current.Append(Inv($"{width:0.##} w {x1:0.##} {y1:0.##} m {x2:0.##} {y2:0.##} l S\n"));
        return this;
    }

    public SimplePdf FillRect(double x, double y, double w, double h, double gray = 0.92)
    {
        Current.Append(Inv($"q {gray:0.###} g {x:0.##} {y:0.##} {w:0.##} {h:0.##} re f Q\n"));
        return this;
    }

    /// <summary>Approximate Helvetica advance width; exact for digits and the usual punctuation.</summary>
    public static double TextWidth(string text, double size, bool bold = false)
    {
        double units = 0;
        foreach (var c in text)
        {
            units += c switch
            {
                >= '0' and <= '9' => 556,
                '.' or ',' or ' ' => 278,
                '-' => 333,
                >= 'A' and <= 'Z' => bold ? 722 : 667,
                >= 'a' and <= 'z' => bold ? 556 : 500,
                _ => 500,
            };
        }
        return units / 1000 * size;
    }

    public byte[] ToBytes()
    {
        if (_pages.Count == 0) AddPage();
        var objects = new List<string>
        {
            "<< /Type /Catalog /Pages 2 0 R >>",
            "", // pages, filled below
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
        };
        var kids = new List<string>();
        foreach (var page in _pages)
        {
            var content = page.ToString();
            objects.Add($"<< /Length {Encoding.Latin1.GetByteCount(content)} >>\nstream\n{content}endstream");
            var contentId = objects.Count;
            objects.Add(Inv($"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PageWidth:0.##} {PageHeight:0.##}] ") +
                        $"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {contentId} 0 R >>");
            kids.Add($"{objects.Count} 0 R");
        }
        objects[1] = $"<< /Type /Pages /Kids [{string.Join(" ", kids)}] /Count {kids.Count} >>";

        using var ms = new MemoryStream();
        void W(string s) { var b = Encoding.Latin1.GetBytes(s); ms.Write(b, 0, b.Length); }

        W("%PDF-1.4\n%\u00e2\u00e3\u00cf\u00d3\n");
        var offsets = new List<long>();
        for (var i = 0; i < objects.Count; i++)
        {
            offsets.Add(ms.Position);
            W($"{i + 1} 0 obj\n{objects[i]}\nendobj\n");
        }
        var xref = ms.Position;
        W($"xref\n0 {objects.Count + 1}\n0000000000 65535 f \n");
        foreach (var o in offsets) W($"{o:D10} 00000 n \n");
        W($"trailer\n<< /Size {objects.Count + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n");
        return ms.ToArray();
    }

    public void Save(string path) => File.WriteAllBytes(path, ToBytes());

    private static string Escape(string s)
    {
        var sb = new StringBuilder(s.Length);
        foreach (var c in s)
        {
            if (c is '(' or ')' or '\\') sb.Append('\\').Append(c);
            else if (c < 32 || c > 255) sb.Append('?');
            else sb.Append(c);
        }
        return sb.ToString();
    }

    private static string Inv(FormattableString s) => s.ToString(CultureInfo.InvariantCulture);
}
