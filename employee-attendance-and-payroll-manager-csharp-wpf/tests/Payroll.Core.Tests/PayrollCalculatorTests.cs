using Payroll.Core.Attendance;
using Payroll.Core.Models;
using Payroll.Core.Payroll;

namespace Payroll.Core.Tests;

public class PayrollCalculatorTests
{
    private static readonly PayPeriod July = MonthlyAttendanceTests.July;

    private static MonthlyAttendance Month(Employee e, IEnumerable<AttendanceRecord>? recs = null) =>
        new AttendanceSummarizer().Summarize(e, July, recs ?? MonthlyAttendanceTests.PerfectMonth(July, e.Id));

    [Fact]
    public void Full_month_salary_with_pf_and_professional_tax()
    {
        var e = MonthlyAttendanceTests.Staff();
        var slip = new PayrollCalculator().Calculate(e, Month(e));

        Assert.Equal(30_000m, slip.Earning(PayCodes.Basic));
        Assert.Equal(12_000m, slip.Earning(PayCodes.Hra));
        Assert.Equal(3_000m, slip.Earning(PayCodes.Allowance));
        Assert.Equal(45_000m, slip.Gross);
        Assert.Equal(1_800m, slip.Deduction(PayCodes.ProvidentFund)); // 12% of the 15,000 ceiling
        Assert.Equal(200m, slip.Deduction(PayCodes.ProfessionalTax));
        Assert.Equal(0m, slip.Deduction(PayCodes.IncomeTax));         // 5.4L a year is under the rebate
        Assert.Equal(43_000m, slip.NetPay);
    }

    [Fact]
    public void Worked_example_from_the_rules_document()
    {
        var e = MonthlyAttendanceTests.Staff();
        var slip = new PayrollCalculator().Calculate(e, Month(e, MonthlyAttendanceTests.DocumentedMonth()));
        Assert.Equal(26_612.90m, slip.Earning(PayCodes.Basic));
        Assert.Equal(10_645.16m, slip.Earning(PayCodes.Hra));
        Assert.Equal(2_661.29m, slip.Earning(PayCodes.Allowance));
        Assert.Equal(39_919.35m, slip.Gross);
        Assert.Equal(37_919.35m, slip.NetPay);
    }

    [Fact]
    public void Loss_of_pay_prorates_by_calendar_days()
    {
        var e = MonthlyAttendanceTests.Staff();
        var recs = MonthlyAttendanceTests.PerfectMonth(July);
        recs.RemoveAll(r => r.Date.Day is 1 or 2); // two absences
        var slip = new PayrollCalculator().Calculate(e, Month(e, recs));
        Assert.Equal(Math.Round(30_000m * 29 / 31, 2), slip.Earning(PayCodes.Basic));
    }

    [Fact]
    public void Salaried_overtime_uses_26_day_8_hour_base()
    {
        var e = MonthlyAttendanceTests.Staff() with { MonthlyBasic = 26_000m };
        var recs = MonthlyAttendanceTests.PerfectMonth(July);
        // stay two extra hours on one day
        var first = recs.First(r => r.Date.Day == 1);
        recs[recs.IndexOf(first)] = first with { ClockOut = new TimeOnly(20, 25) };
        var calc = new PayrollCalculator();
        Assert.Equal(125m, calc.SalariedHourlyRate(e));
        var slip = calc.Calculate(e, Month(e, recs));
        Assert.Equal(2 * 125m * 1.5m, slip.Earning(PayCodes.Overtime));
    }

    [Fact]
    public void Hourly_worker_is_paid_for_hours_and_paid_leave()
    {
        var e = new Employee { Id = "H1", Name = "Hourly", PayType = PayType.Hourly, HourlyRate = 200m };
        var recs = MonthlyAttendanceTests.PerfectMonth(July, "H1");
        recs.RemoveAll(r => r.Date.Day is 1 or 2);
        recs.Add(new AttendanceRecord { EmployeeId = "H1", Date = new(2025, 7, 1), Leave = LeaveType.Paid });
        var slip = new PayrollCalculator().Calculate(e, Month(e, recs));

        // 21 worked days; 9:25-18:30 is 8h05 worked, of which 0 is overtime (under one block)
        Assert.Equal(Math.Round(21 * (485m / 60) * 200m, 2), slip.Earning(PayCodes.RegularHours));
        Assert.Equal(8 * 200m, slip.Earning(PayCodes.LeavePay));
        Assert.Equal(0m, slip.Deduction(PayCodes.ProvidentFund));
    }

    [Theory]
    [InlineData(1_275_000, 0)]          // taxable 12L: full rebate
    [InlineData(1_285_000, 10_400)]     // taxable 12.1L: marginal relief caps tax at the 10k excess
    [InlineData(1_800_000, 150_800)]    // 20k + 40k + 60k + 25k = 145k, plus 4% cess
    [InlineData(3_075_000, 499_200)]    // 20k+40k+60k+80k+100k + 30% of 6L = 480k, plus cess
    public void Annual_income_tax_follows_slabs(decimal annualGross, decimal expected)
    {
        Assert.Equal(expected, new DeductionCalculator().AnnualIncomeTax(annualGross));
    }

    [Theory]
    [InlineData(24_999, 0)]
    [InlineData(25_000, 200)]
    public void Professional_tax_band(decimal gross, decimal expected)
    {
        Assert.Equal(expected, new DeductionCalculator().ProfessionalTax(gross));
    }

    [Fact]
    public void Net_pay_is_gross_minus_deductions()
    {
        var e = MonthlyAttendanceTests.Staff() with { MonthlyBasic = 150_000m };
        var slip = new PayrollCalculator().Calculate(e, Month(e));
        Assert.True(slip.Deduction(PayCodes.IncomeTax) > 0);
        Assert.Equal(slip.Gross - slip.TotalDeductions, slip.NetPay);
    }

    [Fact]
    public void Attendance_for_another_employee_is_rejected()
    {
        var e = MonthlyAttendanceTests.Staff();
        var other = MonthlyAttendanceTests.Staff("E2");
        Assert.Throws<ArgumentException>(() => new PayrollCalculator().Calculate(e, Month(other)));
    }
}
