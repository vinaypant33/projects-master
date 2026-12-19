namespace Payroll.Core.Attendance;

/// <summary>Paid company holidays. Work done on these days is paid as off-day overtime.</summary>
public sealed class HolidayCalendar
{
    private readonly Dictionary<DateOnly, string> _days = new();

    public HolidayCalendar Add(DateOnly date, string name)
    {
        _days[date] = name;
        return this;
    }

    public bool IsHoliday(DateOnly date) => _days.ContainsKey(date);

    public string? NameOf(DateOnly date) => _days.TryGetValue(date, out var n) ? n : null;

    public IReadOnlySet<DateOnly> Dates => _days.Keys.ToHashSet();

    public IEnumerable<KeyValuePair<DateOnly, string>> All => _days.OrderBy(kv => kv.Key);

    /// <summary>Fixed-date national holidays used for the sample company.</summary>
    public static HolidayCalendar Sample(params int[] years)
    {
        var cal = new HolidayCalendar();
        foreach (var y in years)
        {
            cal.Add(new DateOnly(y, 1, 26), "Republic Day")
               .Add(new DateOnly(y, 5, 1), "Labour Day")
               .Add(new DateOnly(y, 8, 15), "Independence Day")
               .Add(new DateOnly(y, 10, 2), "Gandhi Jayanti")
               .Add(new DateOnly(y, 12, 25), "Christmas");
        }
        return cal;
    }
}
