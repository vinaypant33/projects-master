using System.Globalization;
using System.Text;
using Pos.Core.Models;

namespace Pos.Core.Sales;

/// <summary>Formats a sale as a fixed-width thermal-printer receipt (default 40 columns).</summary>
public sealed class ReceiptPrinter
{
    private static readonly CultureInfo Inv = CultureInfo.InvariantCulture;

    public string StoreName { get; init; } = "SAMPLE MART";
    public string AddressLine { get; init; } = "Demo store - synthetic data";
    public int Width { get; init; } = 40;

    public string Format(Sale sale)
    {
        var sb = new StringBuilder();
        Center(sb, StoreName);
        Center(sb, AddressLine);
        Center(sb, sale.Kind == SaleKind.Return ? "CREDIT NOTE" : "TAX INVOICE");
        Rule(sb);
        sb.AppendLine(Pair($"No {sale.ReceiptNo}", sale.Timestamp.ToString("dd-MM-yyyy HH:mm", Inv)));
        if (sale.OriginalReceiptNo is not null) sb.AppendLine($"Against {sale.OriginalReceiptNo}");
        if (sale.Cashier.Length > 0) sb.AppendLine($"Cashier {sale.Cashier}");
        Rule(sb);

        foreach (var l in sale.Lines)
        {
            sb.AppendLine(Fit(l.Name, Width));
            sb.AppendLine(Pair($"  {l.Quantity} x {M(l.UnitPrice)}  GST {l.TaxRate * 100:0}%", M(l.UnitPrice * l.Quantity)));
            if (l.Discount != 0) sb.AppendLine(Pair("  discount", M(-l.Discount)));
        }
        Rule(sb);
        sb.AppendLine(Pair("Taxable value", M(sale.TaxableValue)));
        foreach (var g in sale.Lines.GroupBy(l => l.TaxRate).OrderBy(g => g.Key).Where(g => g.Key > 0))
        {
            var tax = g.Sum(l => l.Tax);
            var cgst = Money.Round(tax / 2);
            var half = (g.Key * 50).ToString("0.##", Inv);
            sb.AppendLine(Pair($"  CGST {half}%", M(cgst)));
            sb.AppendLine(Pair($"  SGST {half}%", M(tax - cgst)));
        }
        if (sale.RoundOff != 0) sb.AppendLine(Pair("Round off", M(sale.RoundOff)));
        sb.AppendLine(Pair(sale.Kind == SaleKind.Return ? "REFUND" : "TOTAL", M(sale.Total)));
        Rule(sb);
        foreach (var p in sale.Payments) sb.AppendLine(Pair(p.Method.ToString().ToUpperInvariant(), M(p.Amount)));
        if (sale.Change > 0) sb.AppendLine(Pair("Change", M(sale.Change)));
        sb.AppendLine(Pair("Items", sale.Lines.Sum(l => Math.Abs(l.Quantity)).ToString(Inv)));
        if (sale.Discount > 0) sb.AppendLine(Pair("You saved", M(sale.Discount)));
        Rule(sb);
        Center(sb, "Thank you, visit again");
        return sb.ToString();
    }

    private string Pair(string left, string right)
    {
        var space = Width - right.Length - 1;
        return Fit(left, space).PadRight(space) + " " + right;
    }

    private void Center(StringBuilder sb, string text)
    {
        text = Fit(text, Width);
        sb.AppendLine(text.PadLeft((Width + text.Length) / 2));
    }

    private void Rule(StringBuilder sb) => sb.AppendLine(new string('-', Width));

    private static string Fit(string s, int width) => s.Length <= width ? s : s[..Math.Max(0, width)];

    private static string M(decimal v) => v.ToString("0.00", Inv);
}
