using System.Text.Json;
using System.Text.Json.Serialization;
using Payroll.Core.Models;

namespace Payroll.Core.Data;

/// <summary>
/// File-backed store: the whole data set lives in one JSON file and is
/// rewritten after every change. Fine for a single desk with a few hundred
/// employees; use the SQL Server repository for anything shared.
/// </summary>
public sealed class JsonFileStore : InMemoryStore
{
    private static readonly JsonSerializerOptions Options = new()
    {
        WriteIndented = true,
        Converters = { new JsonStringEnumConverter() },
    };

    private readonly string _path;
    private bool _batching;

    public JsonFileStore(string path)
    {
        _path = path;
        if (File.Exists(path)) Load();
    }

    public string Path => _path;

    public override void Upsert(Employee employee)
    {
        base.Upsert(employee);
        Save();
    }

    public override bool Delete(string id)
    {
        var removed = base.Delete(id);
        if (removed) Save();
        return removed;
    }

    public override void Upsert(AttendanceRecord record)
    {
        base.Upsert(record);
        if (!_batching) Save();
    }

    public override void UpsertMany(IEnumerable<AttendanceRecord> records)
    {
        _batching = true;
        try { base.UpsertMany(records); }
        finally { _batching = false; }
        Save();
    }

    public override bool Delete(string employeeId, DateOnly date)
    {
        var removed = base.Delete(employeeId, date);
        if (removed) Save();
        return removed;
    }

    public void Save()
    {
        var dir = System.IO.Path.GetDirectoryName(System.IO.Path.GetFullPath(_path));
        if (!string.IsNullOrEmpty(dir)) Directory.CreateDirectory(dir);
        var data = new FileData(GetAll().ToList(), Records.Values.OrderBy(r => r.EmployeeId).ThenBy(r => r.Date).ToList());
        var tmp = _path + ".tmp";
        File.WriteAllText(tmp, JsonSerializer.Serialize(data, Options));
        File.Move(tmp, _path, overwrite: true);
    }

    private void Load()
    {
        var data = JsonSerializer.Deserialize<FileData>(File.ReadAllText(_path), Options)
                   ?? new FileData(new(), new());
        foreach (var e in data.Employees) Employees[e.Id] = e;
        foreach (var r in data.Attendance) Records[(r.EmployeeId, r.Date)] = r;
    }

    private sealed record FileData(List<Employee> Employees, List<AttendanceRecord> Attendance);
}
