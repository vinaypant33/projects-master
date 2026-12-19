using System.Text.Json;
using System.Text.Json.Serialization;
using Pos.Core.Models;

namespace Pos.Core.Data;

/// <summary>
/// File-backed store in a folder:
/// <c>products.json</c> (rewritten on change), and <c>movements.jsonl</c> and
/// <c>sales.jsonl</c> (append-only, one JSON object per line). Appending means a
/// crash can at worst lose the last line, never rewrite history, and the
/// journals double as an audit trail.
/// </summary>
public sealed class JournalStore : InMemoryStore, IDisposable
{
    private static readonly JsonSerializerOptions Json = new()
    {
        Converters = { new JsonStringEnumConverter() },
    };

    private static readonly JsonSerializerOptions Pretty = new(Json) { WriteIndented = true };

    private readonly string _dir;
    private bool _loading;
    private StreamWriter? _movementLog, _salesLog;

    public JournalStore(string directory)
    {
        _dir = directory;
        Directory.CreateDirectory(directory);
        Load();
    }

    public string Folder => _dir;
    private string ProductsFile => Path.Combine(_dir, "products.json");
    private string MovementsFile => Path.Combine(_dir, "movements.jsonl");
    private string SalesFile => Path.Combine(_dir, "sales.jsonl");

    public override void Save(Product product)
    {
        base.Save(product);
        if (_loading) return;
        var tmp = ProductsFile + ".tmp";
        File.WriteAllText(tmp, JsonSerializer.Serialize(All(), Pretty));
        File.Move(tmp, ProductsFile, overwrite: true);
    }

    public override void Append(IEnumerable<StockMovement> movements)
    {
        var list = movements.ToList();
        base.Append(list);
        if (!_loading) AppendLines(_movementLog ??= OpenLog(MovementsFile), list);
    }

    public override void Add(Sale sale)
    {
        base.Add(sale);
        if (!_loading) AppendLines(_salesLog ??= OpenLog(SalesFile), new[] { sale });
    }

    public void Dispose()
    {
        _movementLog?.Dispose();
        _salesLog?.Dispose();
        _movementLog = _salesLog = null;
    }

    // Keep each journal open for the life of the store: reopening the file for
    // every sale made a 90-day simulation spend most of its time in file opens.
    private static StreamWriter OpenLog(string path) =>
        new(new FileStream(path, FileMode.Append, FileAccess.Write, FileShare.Read)) { AutoFlush = true };

    private static void AppendLines<T>(StreamWriter w, IEnumerable<T> items)
    {
        foreach (var item in items) w.WriteLine(JsonSerializer.Serialize(item, Json));
    }

    private void Load()
    {
        _loading = true;
        try
        {
            if (File.Exists(ProductsFile))
                foreach (var p in JsonSerializer.Deserialize<List<Product>>(File.ReadAllText(ProductsFile), Json) ?? new())
                    Save(p);
            Append(ReadLines<StockMovement>(MovementsFile));
            foreach (var s in ReadLines<Sale>(SalesFile)) Add(s);
        }
        finally
        {
            _loading = false;
        }
    }

    private static IEnumerable<T> ReadLines<T>(string path)
    {
        if (!File.Exists(path)) yield break;
        // another store (e.g. the app while the CLI reports) may hold the journal open for appending
        using var reader = new StreamReader(new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite));
        while (reader.ReadLine() is { } line)
        {
            if (string.IsNullOrWhiteSpace(line)) continue;
            T? item;
            try { item = JsonSerializer.Deserialize<T>(line, Json); }
            catch (JsonException) { continue; } // a torn last line after a crash
            if (item is not null) yield return item;
        }
    }
}
