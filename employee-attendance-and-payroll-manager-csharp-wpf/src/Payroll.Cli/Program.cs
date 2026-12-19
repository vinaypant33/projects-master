using Payroll.Cli;
using Payroll.Core.Attendance;
using Payroll.Core.Data;
using Payroll.Core.Export;
using Payroll.Core.Models;
using Payroll.Core.Payroll;
using Payroll.Core.Seed;

const string Usage = """
    payroll <command> [options]

      seed        --data out/payroll.json --from 2025-06 --to 2025-08 [--seed 42] [--employees 24]
      attendance  --data out/payroll.json --period 2025-07
      run         --data out/payroll.json --period 2025-07
      payslip     --data out/payroll.json --period 2025-07 --employee E1001
      export      --data out/payroll.json --period 2025-07 [--format xlsx|csv|pdf] [--out out]
    """;

try
{
    var a = new Args(args);
    var dataPath = a.Get("data", Path.Combine("out", "payroll.json"));
    switch (a.Command)
    {
        case "seed":
            Seed(dataPath, a);
            break;
        case "attendance":
            PrintAttendance(Service(dataPath, out _), Period(a));
            break;
        case "run":
            PrintRegister(Service(dataPath, out _).Run(Period(a)));
            break;
        case "payslip":
            var run = Service(dataPath, out _).Run(Period(a));
            var id = a.Get("employee") ?? throw new ArgumentException("--employee is required");
            var slip = run.Payslips.FirstOrDefault(p => p.Employee.Id.Equals(id, StringComparison.OrdinalIgnoreCase))
                       ?? throw new ArgumentException($"No payslip for {id} in {run.Period}.");
            Console.Write(PayslipText.Render(slip));
            break;
        case "export":
            Export(Service(dataPath, out _).Run(Period(a)), a);
            break;
        default:
            Console.WriteLine(Usage);
            break;
    }
    return 0;
}
catch (Exception ex) when (ex is ArgumentException or FormatException or FileNotFoundException)
{
    Console.Error.WriteLine($"error: {ex.Message}");
    return 2;
}

static PayPeriod Period(Args a) => PayPeriod.Parse(a.Get("period") ?? throw new ArgumentException("--period is required"));

static HolidayCalendar Holidays() => HolidayCalendar.Sample(2025, 2026);

static PayrollService Service(string path, out JsonFileStore store)
{
    if (!File.Exists(path)) throw new FileNotFoundException($"{path} not found; run 'payroll seed' first.");
    store = new JsonFileStore(path);
    return new PayrollService(store, store, new AttendanceSummarizer(holidays: Holidays()));
}

static void Seed(string path, Args a)
{
    var from = PayPeriod.Parse(a.Get("from", "2025-06"));
    var to = PayPeriod.Parse(a.Get("to", "2025-08"));
    var data = new SampleData(int.Parse(a.Get("seed", "42")));
    if (File.Exists(path)) File.Delete(path);
    var store = new JsonFileStore(path);
    var employees = data.Employees(int.Parse(a.Get("employees", "24")));
    foreach (var e in employees) store.Upsert(e);
    var records = data.Attendance(employees, from.Start, to.End, Holidays().Dates);
    store.UpsertMany(records);
    Console.WriteLine($"Wrote {employees.Count} employees and {records.Count} attendance records ({from}..{to}) to {path}");
}

static void Export(PayrollRun run, Args a)
{
    var dir = a.Get("out", "out");
    Directory.CreateDirectory(dir);
    var format = a.Get("format", "xlsx").ToLowerInvariant();
    var path = Path.Combine(dir, $"payroll-{run.Period}.{format}");
    if (format == "xlsx") PayrollReports.WriteXlsx(run, path);
    else if (format == "csv") PayrollReports.WriteCsv(run, path);
    else if (format == "pdf")
    {
        path = Path.Combine(dir, $"payslips-{run.Period}.pdf");
        PayslipPdf.Save(run.Payslips, path);
    }
    else throw new ArgumentException($"Unknown format '{format}'.");
    Console.WriteLine($"Wrote {path}");
}

static void PrintAttendance(PayrollService service, PayPeriod period)
{
    Console.WriteLine($"Attendance {period}");
    Console.WriteLine($"{"Emp",-6} {"Work",4} {"Pres",4} {"Half",4} {"PL",3} {"UL",3} {"Abs",3} {"Miss",4} {"Late",4} {"OT h",6} {"Off h",6} {"LOP",5}");
    foreach (var m in service.AttendanceFor(period))
    {
        Console.WriteLine($"{m.EmployeeId,-6} {m.WorkingDays,4} {m.PresentDays,4} {m.HalfDays,4} {m.PaidLeaveDays,3} " +
                          $"{m.UnpaidLeaveDays,3} {m.AbsentDays,3} {m.MissingPunchDays,4} {m.LateMarks,4} " +
                          $"{m.OvertimeHours,6:0.00} {m.OffDayOvertimeHours,6:0.00} {m.LossOfPayDays,5:0.0}");
    }
}

static void PrintRegister(PayrollRun run)
{
    Console.WriteLine($"Payroll register {run.Period}");
    Console.WriteLine($"{"Emp",-6} {"Name",-20} {"Type",-7} {"Payable",7} {"Gross",11} {"Deduct",10} {"Net",11}");
    foreach (var p in run.Payslips)
    {
        Console.WriteLine($"{p.Employee.Id,-6} {p.Employee.Name,-20} {p.Employee.PayType,-7} {p.Attendance.PayableDays,7:0.0} " +
                          $"{p.Gross,11:N2} {p.TotalDeductions,10:N2} {p.NetPay,11:N2}");
    }
    Console.WriteLine(new string('-', 78));
    Console.WriteLine($"{"Total",-43} {run.TotalGross,11:N2} {run.TotalDeductions,10:N2} {run.TotalNet,11:N2}");
    Console.WriteLine($"Overtime paid: {run.TotalOvertime:N2}");
}
