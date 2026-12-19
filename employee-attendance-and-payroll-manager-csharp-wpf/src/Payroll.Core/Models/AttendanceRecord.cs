namespace Payroll.Core.Models;

public enum LeaveType
{
    None,
    Paid,
    Unpaid,
}

/// <summary>
/// One employee on one date. Either clock times (a worked day) or a leave type.
/// A working day with no record at all counts as absent.
/// </summary>
public sealed record AttendanceRecord
{
    public required string EmployeeId { get; init; }
    public DateOnly Date { get; init; }
    public TimeOnly? ClockIn { get; init; }
    public TimeOnly? ClockOut { get; init; }
    public LeaveType Leave { get; init; } = LeaveType.None;
    public string Note { get; init; } = "";

    public bool IsLeave => Leave != LeaveType.None;
}
