using Payroll.Core.Models;

namespace Payroll.Core.Data;

public interface IEmployeeRepository
{
    IReadOnlyList<Employee> GetAll();
    Employee? Get(string id);
    void Upsert(Employee employee);
    bool Delete(string id);
}

public interface IAttendanceRepository
{
    IReadOnlyList<AttendanceRecord> Between(DateOnly from, DateOnly to);

    /// <summary>Inserts or replaces the record for (EmployeeId, Date).</summary>
    void Upsert(AttendanceRecord record);

    void UpsertMany(IEnumerable<AttendanceRecord> records);
    bool Delete(string employeeId, DateOnly date);
}
