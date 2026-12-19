namespace Payroll.Core.Models;

/// <summary>A calendar month payroll period.</summary>
public readonly record struct PayPeriod(int Year, int Month)
{
    public DateOnly Start => new(Year, Month, 1);
    public DateOnly End => Start.AddMonths(1).AddDays(-1);
    public int CalendarDays => DateTime.DaysInMonth(Year, Month);

    public IEnumerable<DateOnly> Dates()
    {
        for (var d = Start; d <= End; d = d.AddDays(1)) yield return d;
    }

    public PayPeriod Next() => Month == 12 ? new(Year + 1, 1) : new(Year, Month + 1);

    public static PayPeriod Parse(string text)
    {
        // "2025-07"
        var parts = text.Split('-');
        if (parts.Length != 2 || !int.TryParse(parts[0], out var y) || !int.TryParse(parts[1], out var m)
            || m is < 1 or > 12)
            throw new FormatException($"Expected a period like 2025-07, got '{text}'.");
        return new PayPeriod(y, m);
    }

    public override string ToString() => $"{Year:D4}-{Month:D2}";
}
