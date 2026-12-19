using Payroll.Core.Models;

namespace Payroll.Core.Data;

/// <summary>Employees and attendance held in dictionaries. Used by tests and as the base of the JSON store.</summary>
public class InMemoryStore : IEmployeeRepository, IAttendanceRepository
{
    protected readonly Dictionary<string, Employee> Employees = new(StringComparer.OrdinalIgnoreCase);
    protected readonly Dictionary<(string, DateOnly), AttendanceRecord> Records = new();

    public IReadOnlyList<Employee> GetAll() => Employees.Values.OrderBy(e => e.Id).ToList();

    public Employee? Get(string id) => Employees.TryGetValue(id, out var e) ? e : null;

    public virtual void Upsert(Employee employee)
    {
        if (string.IsNullOrWhiteSpace(employee.Id)) throw new ArgumentException("Employee id is required.");
        Employees[employee.Id] = employee;
    }

    public virtual bool Delete(string id)
    {
        var removed = Employees.Remove(id);
        if (removed)
        {
            foreach (var key in Records.Keys.Where(k => string.Equals(k.Item1, id, StringComparison.OrdinalIgnoreCase)).ToList())
                Records.Remove(key);
        }
        return removed;
    }

    public IReadOnlyList<AttendanceRecord> Between(DateOnly from, DateOnly to) =>
        Records.Values.Where(r => r.Date >= from && r.Date <= to)
            .OrderBy(r => r.EmployeeId).ThenBy(r => r.Date).ToList();

    public virtual void Upsert(AttendanceRecord record)
    {
        if (record.IsLeave && (record.ClockIn is not null || record.ClockOut is not null))
            throw new ArgumentException("A leave day cannot also have punches.");
        Records[(record.EmployeeId, record.Date)] = record;
    }

    public virtual void UpsertMany(IEnumerable<AttendanceRecord> records)
    {
        foreach (var r in records) Upsert(r);
    }

    public virtual bool Delete(string employeeId, DateOnly date) => Records.Remove((employeeId, date));
}
