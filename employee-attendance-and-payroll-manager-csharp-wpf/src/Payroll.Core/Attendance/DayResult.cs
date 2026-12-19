namespace Payroll.Core.Attendance;

public enum DayStatus
{
    Present,
    HalfDay,
    Absent,
    PaidLeave,
    UnpaidLeave,
    MissingPunch,
    WeeklyOff,
    Holiday,
}

/// <summary>How one calendar day counts for one employee.</summary>
public sealed record DayResult(
    DateOnly Date,
    DayStatus Status,
    int WorkedMinutes,
    int LateMinutes,
    int OvertimeMinutes)
{
    public bool IsLate => LateMinutes > 0;
    public bool IsOffDay => Status is DayStatus.WeeklyOff or DayStatus.Holiday;
}
