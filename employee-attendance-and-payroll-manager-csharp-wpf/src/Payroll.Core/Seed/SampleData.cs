using Payroll.Core.Models;

namespace Payroll.Core.Seed;

/// <summary>
/// Synthetic employees and punch data. Everything comes from a seeded
/// <see cref="Random"/>, so the same seed always gives the same company.
/// </summary>
public sealed class SampleData
{
    private static readonly string[] FirstNames =
    {
        "Aarav", "Diya", "Kabir", "Meera", "Rohan", "Ananya", "Vikram", "Isha",
        "Arjun", "Neha", "Siddharth", "Pooja", "Karan", "Riya", "Aditya", "Sneha",
        "Manish", "Kavya", "Rahul", "Tanvi", "Nikhil", "Shreya", "Varun", "Priya",
    };

    private static readonly string[] LastNames =
    {
        "Sharma", "Iyer", "Mehta", "Nair", "Rao", "Kapoor", "Joshi", "Menon",
        "Gupta", "Pillai", "Desai", "Bhat", "Kulkarni", "Reddy", "Singh", "Das",
    };

    private static readonly (string Dept, string[] Titles, bool Hourly)[] Departments =
    {
        ("Operations", new[] { "Operations Executive", "Shift Supervisor" }, false),
        ("Warehouse", new[] { "Picker", "Forklift Operator", "Loader" }, true),
        ("Finance", new[] { "Accountant", "Payroll Analyst" }, false),
        ("Sales", new[] { "Sales Executive", "Account Manager" }, false),
        ("HR", new[] { "HR Executive" }, false),
        ("IT", new[] { "Support Engineer", "Developer" }, false),
    };

    private readonly Random _rng;
    private readonly ShiftPolicy _shift;

    public SampleData(int seed = 42, ShiftPolicy? shift = null)
    {
        _rng = new Random(seed);
        _shift = shift ?? ShiftPolicy.Default;
    }

    public List<Employee> Employees(int count = 24)
    {
        var list = new List<Employee>(count);
        for (var i = 0; i < count; i++)
        {
            var (dept, titles, hourly) = Departments[i % Departments.Length];
            var name = $"{FirstNames[_rng.Next(FirstNames.Length)]} {LastNames[_rng.Next(LastNames.Length)]}";
            var join = new DateOnly(2019, 1, 1).AddDays(_rng.Next(0, 6 * 365));
            list.Add(hourly
                ? new Employee
                {
                    Id = $"E{1001 + i}",
                    Name = name,
                    Department = dept,
                    Designation = titles[_rng.Next(titles.Length)],
                    PayType = PayType.Hourly,
                    HourlyRate = RoundTo(_rng.Next(180, 451), 5),
                    JoinDate = join,
                }
                : new Employee
                {
                    Id = $"E{1001 + i}",
                    Name = name,
                    Department = dept,
                    Designation = titles[_rng.Next(titles.Length)],
                    PayType = PayType.Monthly,
                    MonthlyBasic = RoundTo(_rng.Next(18_000, 90_001), 500),
                    HraRate = 0.40m,
                    FixedAllowance = RoundTo(_rng.Next(1_500, 8_001), 250),
                    JoinDate = join,
                });
        }
        return list;
    }

    /// <summary>Punches and leave for every employee for every day in [from, to].</summary>
    public List<AttendanceRecord> Attendance(
        IEnumerable<Employee> employees, DateOnly from, DateOnly to,
        IReadOnlySet<DateOnly>? holidays = null)
    {
        var records = new List<AttendanceRecord>();
        foreach (var e in employees)
        {
            for (var d = from; d <= to; d = d.AddDays(1))
            {
                var off = _shift.WeeklyOffs.Contains(d.DayOfWeek) || (holidays?.Contains(d) ?? false);
                var r = off ? OffDay(e, d) : WorkingDay(e, d);
                if (r is not null) records.Add(r);
            }
        }
        return records;
    }

    private AttendanceRecord? WorkingDay(Employee e, DateOnly d)
    {
        var p = _rng.NextDouble();
        if (p < 0.04) return new AttendanceRecord { EmployeeId = e.Id, Date = d, Leave = LeaveType.Paid };
        if (p < 0.06) return new AttendanceRecord { EmployeeId = e.Id, Date = d, Leave = LeaveType.Unpaid };
        if (p < 0.08) return null; // absent, no punches

        var start = _shift.ShiftStart.ToTimeSpan().TotalMinutes;
        var inMin = start - 5 + Normal(0, 12);
        double outMin;
        string note = "";
        if (p < 0.10)
        {
            outMin = inMin + 4 * 60 + _rng.Next(15, 90); // left early: half day
            note = "left early";
        }
        else
        {
            // a normal day is 9h incl. the 1h break; some people stay late
            var extra = _rng.NextDouble() < 0.18 ? _rng.Next(30, 180) : Normal(0, 15);
            outMin = inMin + 9 * 60 + extra;
        }

        var missingOut = p >= 0.10 && p < 0.11;
        return new AttendanceRecord
        {
            EmployeeId = e.Id,
            Date = d,
            ClockIn = ToTime(inMin),
            ClockOut = missingOut ? null : ToTime(outMin),
            Note = missingOut ? "forgot to clock out" : note,
        };
    }

    private AttendanceRecord? OffDay(Employee e, DateOnly d)
    {
        // warehouse staff sometimes come in on a weekly off
        if (e.PayType != PayType.Hourly || _rng.NextDouble() >= 0.15) return null;
        var inMin = 10 * 60 + Normal(0, 20);
        return new AttendanceRecord
        {
            EmployeeId = e.Id,
            Date = d,
            ClockIn = ToTime(inMin),
            ClockOut = ToTime(inMin + _rng.Next(4, 8) * 60),
            Note = "weekend shift",
        };
    }

    private double Normal(double mean, double sd)
    {
        var u1 = 1.0 - _rng.NextDouble();
        var u2 = _rng.NextDouble();
        return mean + sd * Math.Sqrt(-2 * Math.Log(u1)) * Math.Cos(2 * Math.PI * u2);
    }

    private static TimeOnly ToTime(double minutes) =>
        TimeOnly.FromTimeSpan(TimeSpan.FromMinutes(Math.Round(Math.Clamp(minutes, 0, 24 * 60 - 1))));

    private static decimal RoundTo(int value, int step) => value / step * step;
}
