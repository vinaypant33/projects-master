using System.IO;
using System.Windows;
using Payroll.Core.Attendance;
using Payroll.Core.Data;
using Payroll.Core.Models;
using Payroll.Core.Seed;
using Payroll.Wpf.Services;
using Payroll.Wpf.ViewModels;
using Payroll.Wpf.Views;

namespace Payroll.Wpf;

public partial class App : Application
{
    protected override void OnStartup(StartupEventArgs e)
    {
        base.OnStartup(e);
        var path = e.Args.Length > 0
            ? e.Args[0]
            : Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "PayrollManager", "payroll.json");

        var store = new JsonFileStore(path);
        if (store.GetAll().Count == 0) SeedSampleCompany(store);

        var window = new MainWindow { DataContext = new MainViewModel(store, new WpfDialogService()) };
        window.Show();
    }

    /// <summary>First run: fill the store with the synthetic sample company so there is something to look at.</summary>
    private static void SeedSampleCompany(JsonFileStore store)
    {
        var today = DateOnly.FromDateTime(DateTime.Today);
        var current = new PayPeriod(today.Year, today.Month);
        var first = new PayPeriod(current.Start.AddMonths(-2).Year, current.Start.AddMonths(-2).Month);
        var data = new SampleData(42);
        var employees = data.Employees();
        foreach (var emp in employees) store.Upsert(emp);
        var holidays = HolidayCalendar.Sample(first.Year, current.Year);
        store.UpsertMany(data.Attendance(employees, first.Start, today, holidays.Dates));
    }
}
