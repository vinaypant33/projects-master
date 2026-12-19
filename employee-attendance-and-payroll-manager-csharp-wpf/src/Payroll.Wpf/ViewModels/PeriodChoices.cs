using Payroll.Core.Models;

namespace Payroll.Wpf.ViewModels;

internal static class PeriodChoices
{
    /// <summary>This month and the eleven before it, newest first.</summary>
    public static IReadOnlyList<PayPeriod> Recent(int count = 12)
    {
        var today = DateOnly.FromDateTime(DateTime.Today);
        var list = new List<PayPeriod>();
        for (var i = 0; i < count; i++)
        {
            var d = today.AddMonths(-i);
            list.Add(new PayPeriod(d.Year, d.Month));
        }
        return list;
    }
}
