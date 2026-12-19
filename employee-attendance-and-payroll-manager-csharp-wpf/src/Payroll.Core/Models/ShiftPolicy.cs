namespace Payroll.Core.Models;

/// <summary>Working-time rules shared by every employee on the shift.</summary>
public sealed record ShiftPolicy
{
    public TimeOnly ShiftStart { get; init; } = new(9, 30);
    public TimeOnly ShiftEnd { get; init; } = new(18, 30);

    /// <summary>Unpaid break deducted from any day longer than <see cref="BreakAfterHours"/>.</summary>
    public int BreakMinutes { get; init; } = 60;
    public double BreakAfterHours { get; init; } = 5;

    /// <summary>Paid hours in a standard day; time beyond this is overtime.</summary>
    public double StandardHours { get; init; } = 8;

    /// <summary>Overtime is counted in whole blocks of this many minutes (rounded down).</summary>
    public int OvertimeBlockMinutes { get; init; } = 15;

    /// <summary>Arriving within this many minutes after shift start is not late.</summary>
    public int GraceMinutes { get; init; } = 10;

    /// <summary>Every this many late marks in a month costs half a day's pay (0 = off).</summary>
    public int LateMarksPerHalfDay { get; init; } = 3;

    public double FullDayMinHours { get; init; } = 6;
    public double HalfDayMinHours { get; init; } = 4;

    public IReadOnlySet<DayOfWeek> WeeklyOffs { get; init; } =
        new HashSet<DayOfWeek> { DayOfWeek.Saturday, DayOfWeek.Sunday };

    public static ShiftPolicy Default { get; } = new();
}
