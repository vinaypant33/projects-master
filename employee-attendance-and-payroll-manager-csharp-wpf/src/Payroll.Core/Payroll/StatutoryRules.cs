namespace Payroll.Core.Payroll;

/// <summary>An income tax band: income above the previous band's limit and up to <see cref="UpTo"/>.</summary>
public sealed record TaxSlab(decimal? UpTo, decimal Rate);

/// <summary>
/// Statutory deductions. The defaults are a simplified version of Indian rules
/// (EPF, a professional tax band, and the new-regime income tax slabs) for
/// demonstration only; they are configuration, not tax advice.
/// </summary>
public sealed record StatutoryRules
{
    /// <summary>Employee provident fund contribution, as a fraction of earned basic.</summary>
    public decimal PfRate { get; init; } = 0.12m;

    /// <summary>PF is charged on basic up to this monthly wage ceiling.</summary>
    public decimal PfWageCeiling { get; init; } = 15_000m;

    /// <summary>Monthly professional tax by gross pay: (gross at least, tax).</summary>
    public IReadOnlyList<(decimal MinGross, decimal Tax)> ProfessionalTax { get; init; } =
        new[] { (0m, 0m), (25_000m, 200m) };

    public decimal StandardDeduction { get; init; } = 75_000m;

    /// <summary>No income tax is due when annual taxable income is at or below this.</summary>
    public decimal RebateLimit { get; init; } = 1_200_000m;

    public decimal Cess { get; init; } = 0.04m;

    public IReadOnlyList<TaxSlab> Slabs { get; init; } = new[]
    {
        new TaxSlab(400_000m, 0m),
        new TaxSlab(800_000m, 0.05m),
        new TaxSlab(1_200_000m, 0.10m),
        new TaxSlab(1_600_000m, 0.15m),
        new TaxSlab(2_000_000m, 0.20m),
        new TaxSlab(2_400_000m, 0.25m),
        new TaxSlab(null, 0.30m),
    };

    public static StatutoryRules Default { get; } = new();
}

public sealed class DeductionCalculator
{
    private readonly StatutoryRules _rules;

    public DeductionCalculator(StatutoryRules? rules = null) => _rules = rules ?? StatutoryRules.Default;

    public IReadOnlyList<PayLine> For(Payslip slip)
    {
        var lines = new List<PayLine>();
        var basic = slip.Earning(PayCodes.Basic);
        if (basic > 0)
        {
            var pfWage = Math.Min(basic, _rules.PfWageCeiling);
            lines.Add(new PayLine(PayCodes.ProvidentFund, "Provident fund",
                PayrollCalculator.Money(pfWage * _rules.PfRate), $"{_rules.PfRate:P0} of {pfWage:0.##}"));
        }

        var pt = ProfessionalTax(slip.Gross);
        if (pt > 0) lines.Add(new PayLine(PayCodes.ProfessionalTax, "Professional tax", pt));

        var tds = MonthlyIncomeTax(slip.Gross);
        if (tds > 0) lines.Add(new PayLine(PayCodes.IncomeTax, "Income tax (TDS)", tds, "annualised"));
        return lines;
    }

    public decimal ProfessionalTax(decimal gross) =>
        _rules.ProfessionalTax.Where(b => gross >= b.MinGross).Select(b => b.Tax).DefaultIfEmpty(0m).Max();

    /// <summary>Tax on this month's gross as if it were earned every month of the year, divided by 12.</summary>
    public decimal MonthlyIncomeTax(decimal monthlyGross) =>
        PayrollCalculator.Money(AnnualIncomeTax(monthlyGross * 12) / 12);

    public decimal AnnualIncomeTax(decimal annualGross)
    {
        var taxable = Math.Max(0, annualGross - _rules.StandardDeduction);
        if (taxable <= _rules.RebateLimit) return 0m;

        decimal tax = 0, lower = 0;
        foreach (var slab in _rules.Slabs)
        {
            var upper = slab.UpTo ?? decimal.MaxValue;
            if (taxable > lower) tax += (Math.Min(taxable, upper) - lower) * slab.Rate;
            if (taxable <= upper) break;
            lower = upper;
        }

        // Marginal relief: just above the rebate limit the tax may not exceed the
        // income above the limit, otherwise earning 1 rupee more could cost ~60,000.
        tax = Math.Min(tax, taxable - _rules.RebateLimit);
        return Math.Round(tax * (1 + _rules.Cess), 0, MidpointRounding.AwayFromZero);
    }
}
