namespace Payroll.Core.Payroll;

/// <summary>How attendance turns into money. Defaults follow common Indian payroll practice.</summary>
public sealed record PayPolicy
{
    /// <summary>Overtime on a working day is paid at this multiple of the hourly rate.</summary>
    public decimal OvertimeMultiplier { get; init; } = 1.5m;

    /// <summary>Work on a weekly off or holiday is paid at this multiple.</summary>
    public decimal OffDayOvertimeMultiplier { get; init; } = 2.0m;

    /// <summary>Hourly rate for salaried staff = basic / (this many days x standard hours).</summary>
    public int OvertimeBaseDays { get; init; } = 26;

    public decimal StandardHours { get; init; } = 8m;

    public static PayPolicy Default { get; } = new();
}
