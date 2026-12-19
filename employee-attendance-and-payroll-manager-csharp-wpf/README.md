# Employee Attendance & Payroll Manager (C#/WPF)

A Windows desktop app for a small company's HR desk: record clock-in/clock-out
punches and leave, turn them into a monthly attendance sheet (late marks,
half days, overtime, loss-of-pay days), run payroll for monthly and hourly
staff, and export the register to Excel/CSV and payslips to PDF.

**My role:** Software Developer

## What it does

- **Attendance**: each day is Present, Half day, Absent, Paid/Unpaid leave,
  Missing punch, Weekly off or Holiday. Unpaid break, a 10-minute grace period,
  overtime in 15-minute blocks, night shifts past midnight, work on weekly offs
  and holidays paid as off-day overtime.
- **Loss of pay**: absences, unpaid leave, half days, missing punches, every
  3 late marks = half a day, and days before the joining date.
- **Payroll**: monthly staff pro-rated on calendar days (basic, HRA, fixed
  allowance, overtime at basic / 26 / 8 x 1.5); hourly staff paid for hours,
  paid leave and overtime. Deductions: provident fund (12% up to the 15,000
  ceiling), professional tax, and income tax on the new-regime slabs with the
  12 L rebate and marginal relief. Rules and a worked example:
  [`docs/payroll-rules.md`](docs/payroll-rules.md).
- **Exports**: payroll register, attendance sheet and department totals as an
  `.xlsx` workbook (three sheets) or CSV, and payslips as a PDF, one page per
  employee. Both writers are in the core library with no packages: the xlsx is
  written as Office Open XML through `System.IO.Compression`, the PDF with the
  built-in Helvetica fonts.
- **WPF app (MVVM)**: Employees tab (search, add, edit, delete), Attendance tab
  (monthly sheet, day-by-day detail, correct a day's punches or mark leave) and
  Payroll tab (month picker, register, payslip breakdown, export buttons).
  On first start it creates a sample company so there is data to look at.

## Run it

Needs the .NET 10 SDK. The WPF app needs Windows; the core library, console
runner and tests run anywhere .NET does.

```bash
dotnet build EmployeePayroll.sln
dotnet test EmployeePayroll.sln

# desktop app (data file defaults to %LOCALAPPDATA%\PayrollManager\payroll.json)
dotnet run --project src/Payroll.Wpf

# console runner on the same data model
dotnet run --project src/Payroll.Cli -- seed --data out/payroll.json --from 2025-06 --to 2025-08
dotnet run --project src/Payroll.Cli -- attendance --data out/payroll.json --period 2025-07
dotnet run --project src/Payroll.Cli -- run --data out/payroll.json --period 2025-07
dotnet run --project src/Payroll.Cli -- payslip --data out/payroll.json --period 2025-07 --employee E1002
dotnet run --project src/Payroll.Cli -- export --data out/payroll.json --period 2025-07 --format xlsx
dotnet run --project src/Payroll.Cli -- export --data out/payroll.json --period 2025-07 --format pdf
```

The tests use xUnit. On the machine this was built on there was no network
access, so the xUnit packages were restored from the local NuGet cache
(`dotnet restore --source %USERPROFILE%\.nuget\packages`); on a normal machine
`dotnet test` restores them from nuget.org.

## Storage

The app talks to `IEmployeeRepository` / `IAttendanceRepository`:

| Implementation | Used by | Status |
|---|---|---|
| `InMemoryStore` | tests | tested |
| `JsonFileStore` (one JSON file, atomic rewrite) | WPF app, console | tested |
| `SqlServerStore` + [`sql/schema.sql`](sql/schema.sql) | nothing yet | **untested**: written against ADO.NET base classes, needs a `SqlConnection` factory from Microsoft.Data.SqlClient; no SQL Server was available |

## Layout

```
src/Payroll.Core/            class library, no package references
  Models/                    Employee, AttendanceRecord, ShiftPolicy, PayPeriod
  Attendance/                day rules, holiday calendar, monthly summary
  Payroll/                   pay policy, payroll calculator, statutory deductions, payroll service
  Data/                      repository interfaces, in-memory, JSON file, SQL Server (untested)
  Export/                    xlsx writer, CSV/Excel reports, PDF writer, payslip layout
  Seed/SampleData.cs         seeded synthetic employees and punches
src/Payroll.Cli/             console runner (seed, attendance, run, payslip, export)
src/Payroll.Wpf/             WPF app: Mvvm/, ViewModels/, Views/, Services/
tests/Payroll.Core.Tests/    xUnit tests
docs/payroll-rules.md        the rules, with a worked example
.github/workflows/ci.yml     build, test and console smoke test on windows-latest
```

## Results on the sample data

Seed 42, 24 synthetic employees (20 monthly, 4 hourly warehouse staff),
June-August 2025 with five fixed-date holidays: 1,528 attendance records.
Payroll for July 2025 from `payroll run`:

| | July 2025 |
|---|---|
| Working employee-days | 552 (503 present, 7 half days, 25 paid leave, 6 unpaid leave, 10 absent, 1 missing punch) |
| Late marks | 50 |
| Overtime | 176.5 h on working days, 19 h on weekly offs |
| Loss-of-pay days | 24.5 |
| Gross pay | 1,532,193.58 |
| Overtime paid | 70,585.80 |
| Deductions (PF, professional tax, TDS) | 62,068.66 |
| Net pay | 1,470,124.92 |

47 xUnit tests pass: day rules, LOP, pay and deduction maths (including the
worked example in the rules doc and the marginal-relief case), JSON store
round trip, xlsx/CSV content, and PDF structure (every xref offset checked).

What was checked by hand rather than by tests: the WPF app builds and starts,
loads the sample company and shows the employee grid; the exported workbook
opens in pandas/openpyxl with the expected sheets; a payslip PDF page renders
correctly in PyMuPDF. There are no automated UI tests.

## Next steps

- Year-to-date income tax (projected annual income, declarations) instead of
  annualising one month
- Leave balances and accrual, and approval of punch corrections
- Run the SQL Server store against a real instance and add integration tests
- Import punches from a biometric device CSV export
