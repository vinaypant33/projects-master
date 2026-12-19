namespace Payroll.Core.Models;

public enum PayType
{
    /// <summary>Fixed monthly salary, pro-rated by loss-of-pay days.</summary>
    Monthly,

    /// <summary>Paid for the hours actually worked.</summary>
    Hourly,
}

public sealed record Employee
{
    public required string Id { get; init; }
    public required string Name { get; init; }
    public string Department { get; init; } = "";
    public string Designation { get; init; } = "";
    public PayType PayType { get; init; } = PayType.Monthly;

    /// <summary>Monthly basic salary (Monthly pay type).</summary>
    public decimal MonthlyBasic { get; init; }

    /// <summary>House rent allowance as a fraction of basic, e.g. 0.40.</summary>
    public decimal HraRate { get; init; }

    /// <summary>Fixed monthly allowance (conveyance, special allowance...).</summary>
    public decimal FixedAllowance { get; init; }

    /// <summary>Hourly rate (Hourly pay type).</summary>
    public decimal HourlyRate { get; init; }

    public DateOnly JoinDate { get; init; }
    public bool IsActive { get; init; } = true;

    public override string ToString() => $"{Id} {Name}";
}
