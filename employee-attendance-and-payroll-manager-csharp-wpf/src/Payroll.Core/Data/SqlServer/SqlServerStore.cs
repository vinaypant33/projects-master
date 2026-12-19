using System.Data;
using System.Data.Common;
using Payroll.Core.Models;

namespace Payroll.Core.Data.SqlServer;

/// <summary>
/// SQL Server implementation of the repositories, written against the
/// provider-neutral ADO.NET base classes so this library needs no package.
/// Pass a factory such as <c>() =&gt; new SqlConnection(connectionString)</c>
/// from Microsoft.Data.SqlClient. Schema: <c>sql/schema.sql</c>.
///
/// UNTESTED: no SQL Server instance was available while building this
/// project. The app and the test suite use <see cref="JsonFileStore"/> and
/// <see cref="InMemoryStore"/>.
/// </summary>
public sealed class SqlServerStore : IEmployeeRepository, IAttendanceRepository
{
    private const string EmployeeColumns =
        "EmployeeId, Name, Department, Designation, PayType, MonthlyBasic, HraRate, FixedAllowance, HourlyRate, JoinDate, IsActive";

    private readonly Func<DbConnection> _connect;

    public SqlServerStore(Func<DbConnection> connect) => _connect = connect;

    public IReadOnlyList<Employee> GetAll() =>
        Query($"SELECT {EmployeeColumns} FROM dbo.Employee ORDER BY EmployeeId", _ => { }, ReadEmployee);

    public Employee? Get(string id) =>
        Query($"SELECT {EmployeeColumns} FROM dbo.Employee WHERE EmployeeId = @id",
            c => Param(c, "@id", id), ReadEmployee).FirstOrDefault();

    public void Upsert(Employee e) => Execute("""
        MERGE dbo.Employee AS t
        USING (SELECT @id AS EmployeeId) AS s ON t.EmployeeId = s.EmployeeId
        WHEN MATCHED THEN UPDATE SET Name = @name, Department = @dept, Designation = @desig, PayType = @type,
            MonthlyBasic = @basic, HraRate = @hra, FixedAllowance = @allow, HourlyRate = @hourly,
            JoinDate = @join, IsActive = @active
        WHEN NOT MATCHED THEN INSERT (EmployeeId, Name, Department, Designation, PayType, MonthlyBasic, HraRate,
            FixedAllowance, HourlyRate, JoinDate, IsActive)
            VALUES (@id, @name, @dept, @desig, @type, @basic, @hra, @allow, @hourly, @join, @active);
        """, c =>
    {
        Param(c, "@id", e.Id);
        Param(c, "@name", e.Name);
        Param(c, "@dept", e.Department);
        Param(c, "@desig", e.Designation);
        Param(c, "@type", (byte)e.PayType);
        Param(c, "@basic", e.MonthlyBasic);
        Param(c, "@hra", e.HraRate);
        Param(c, "@allow", e.FixedAllowance);
        Param(c, "@hourly", e.HourlyRate);
        Param(c, "@join", e.JoinDate.ToDateTime(TimeOnly.MinValue), DbType.Date);
        Param(c, "@active", e.IsActive);
    });

    public bool Delete(string id) =>
        Execute("DELETE FROM dbo.Employee WHERE EmployeeId = @id", c => Param(c, "@id", id)) > 0;

    public IReadOnlyList<AttendanceRecord> Between(DateOnly from, DateOnly to) => Query("""
        SELECT EmployeeId, WorkDate, ClockIn, ClockOut, Leave, Note FROM dbo.Attendance
        WHERE WorkDate BETWEEN @from AND @to ORDER BY EmployeeId, WorkDate
        """, c =>
    {
        Param(c, "@from", from.ToDateTime(TimeOnly.MinValue), DbType.Date);
        Param(c, "@to", to.ToDateTime(TimeOnly.MinValue), DbType.Date);
    }, ReadAttendance);

    public void Upsert(AttendanceRecord r)
    {
        using var conn = Open();
        UpsertAttendance(conn, null, r);
    }

    public void UpsertMany(IEnumerable<AttendanceRecord> records)
    {
        using var conn = Open();
        using var tx = conn.BeginTransaction();
        foreach (var r in records) UpsertAttendance(conn, tx, r);
        tx.Commit();
    }

    public bool Delete(string employeeId, DateOnly date) =>
        Execute("DELETE FROM dbo.Attendance WHERE EmployeeId = @id AND WorkDate = @date", c =>
        {
            Param(c, "@id", employeeId);
            Param(c, "@date", date.ToDateTime(TimeOnly.MinValue), DbType.Date);
        }) > 0;

    private static void UpsertAttendance(DbConnection conn, DbTransaction? tx, AttendanceRecord r)
    {
        using var cmd = conn.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = """
            MERGE dbo.Attendance AS t
            USING (SELECT @id AS EmployeeId, @date AS WorkDate) AS s
               ON t.EmployeeId = s.EmployeeId AND t.WorkDate = s.WorkDate
            WHEN MATCHED THEN UPDATE SET ClockIn = @in, ClockOut = @out, Leave = @leave, Note = @note
            WHEN NOT MATCHED THEN INSERT (EmployeeId, WorkDate, ClockIn, ClockOut, Leave, Note)
                VALUES (@id, @date, @in, @out, @leave, @note);
            """;
        Param(cmd, "@id", r.EmployeeId);
        Param(cmd, "@date", r.Date.ToDateTime(TimeOnly.MinValue), DbType.Date);
        Param(cmd, "@in", r.ClockIn?.ToTimeSpan(), DbType.Time);
        Param(cmd, "@out", r.ClockOut?.ToTimeSpan(), DbType.Time);
        Param(cmd, "@leave", (byte)r.Leave);
        Param(cmd, "@note", r.Note);
        cmd.ExecuteNonQuery();
    }

    private static Employee ReadEmployee(DbDataReader r) => new()
    {
        Id = r.GetString(0),
        Name = r.GetString(1),
        Department = r.GetString(2),
        Designation = r.GetString(3),
        PayType = (PayType)r.GetByte(4),
        MonthlyBasic = r.GetDecimal(5),
        HraRate = r.GetDecimal(6),
        FixedAllowance = r.GetDecimal(7),
        HourlyRate = r.GetDecimal(8),
        JoinDate = DateOnly.FromDateTime(r.GetDateTime(9)),
        IsActive = r.GetBoolean(10),
    };

    private static AttendanceRecord ReadAttendance(DbDataReader r) => new()
    {
        EmployeeId = r.GetString(0),
        Date = DateOnly.FromDateTime(r.GetDateTime(1)),
        ClockIn = r.IsDBNull(2) ? null : TimeOnly.FromTimeSpan(r.GetFieldValue<TimeSpan>(2)),
        ClockOut = r.IsDBNull(3) ? null : TimeOnly.FromTimeSpan(r.GetFieldValue<TimeSpan>(3)),
        Leave = (LeaveType)r.GetByte(4),
        Note = r.GetString(5),
    };

    private DbConnection Open()
    {
        var conn = _connect();
        conn.Open();
        return conn;
    }

    private List<T> Query<T>(string sql, Action<DbCommand> bind, Func<DbDataReader, T> read)
    {
        using var conn = Open();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        bind(cmd);
        using var reader = cmd.ExecuteReader();
        var list = new List<T>();
        while (reader.Read()) list.Add(read(reader));
        return list;
    }

    private int Execute(string sql, Action<DbCommand> bind)
    {
        using var conn = Open();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        bind(cmd);
        return cmd.ExecuteNonQuery();
    }

    private static void Param(DbCommand cmd, string name, object? value, DbType? type = null)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name;
        p.Value = value ?? DBNull.Value;
        if (type is { } t) p.DbType = t;
        cmd.Parameters.Add(p);
    }
}
