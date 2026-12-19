using Payroll.Core.Models;

namespace Payroll.Core.Attendance;

/// <summary>Turns one day's punches (or their absence) into a <see cref="DayResult"/>.</summary>
public sealed class AttendanceCalculator
{
    private readonly ShiftPolicy _shift;

    public AttendanceCalculator(ShiftPolicy? shift = null) => _shift = shift ?? ShiftPolicy.Default;

    public ShiftPolicy Shift => _shift;

    public DayResult Evaluate(DateOnly date, AttendanceRecord? record, bool isHoliday = false)
    {
        var offStatus = isHoliday ? DayStatus.Holiday
            : _shift.WeeklyOffs.Contains(date.DayOfWeek) ? DayStatus.WeeklyOff
            : (DayStatus?)null;

        if (record is null || record.IsLeave)
        {
            if (offStatus is { } off) return new DayResult(date, off, 0, 0, 0);
            var status = record?.Leave switch
            {
                LeaveType.Paid => DayStatus.PaidLeave,
                LeaveType.Unpaid => DayStatus.UnpaidLeave,
                _ => DayStatus.Absent,
            };
            return new DayResult(date, status, 0, 0, 0);
        }

        if (record.ClockIn is null || record.ClockOut is null)
        {
            return new DayResult(date, offStatus ?? DayStatus.MissingPunch, 0, 0, 0);
        }

        var worked = WorkedMinutes(record.ClockIn.Value, record.ClockOut.Value);

        // Any time worked on a weekly off or holiday is overtime.
        if (offStatus is { } offDay)
        {
            return new DayResult(date, offDay, worked, 0, RoundOvertime(worked));
        }

        var late = LateMinutes(record.ClockIn.Value);
        var status2 = worked >= _shift.FullDayMinHours * 60 ? DayStatus.Present
            : worked >= _shift.HalfDayMinHours * 60 ? DayStatus.HalfDay
            : DayStatus.Absent;
        var overtime = RoundOvertime(worked - (int)(_shift.StandardHours * 60));
        return new DayResult(date, status2, worked, late, overtime);
    }

    /// <summary>Minutes between the punches minus the unpaid break. Handles shifts past midnight.</summary>
    public int WorkedMinutes(TimeOnly clockIn, TimeOnly clockOut)
    {
        var span = clockOut - clockIn; // TimeOnly subtraction wraps around midnight
        var minutes = (int)span.TotalMinutes;
        if (minutes > _shift.BreakAfterHours * 60) minutes -= _shift.BreakMinutes;
        return Math.Max(0, minutes);
    }

    public int LateMinutes(TimeOnly clockIn)
    {
        var minutes = (int)(clockIn - _shift.ShiftStart).TotalMinutes;
        // a clock-in before the shift start wraps to ~24h; treat anything past 12h as early
        if (minutes > 12 * 60) return 0;
        return minutes > _shift.GraceMinutes ? minutes : 0;
    }

    private int RoundOvertime(int minutes)
    {
        if (minutes <= 0) return 0;
        var block = Math.Max(1, _shift.OvertimeBlockMinutes);
        return minutes / block * block;
    }
}
