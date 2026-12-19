using System.Data;
using System.Data.Common;
using Pos.Core.Models;

namespace Pos.Core.Data.SqlServer;

/// <summary>
/// SQL Server implementation of the three repositories, written against the
/// ADO.NET base classes so the core library needs no package. Pass a factory
/// such as <c>() =&gt; new SqlConnection(cs)</c> from Microsoft.Data.SqlClient.
/// Schema: <c>sql/schema.sql</c>.
///
/// UNTESTED: no SQL Server instance was available while building this project.
/// The app, console runner and tests use <see cref="JournalStore"/> and
/// <see cref="InMemoryStore"/>.
/// </summary>
public sealed class SqlServerStore : IProductRepository, IStockLedger, ISalesRepository
{
    private const string ProductCols = "Sku, Name, Category, Barcode, Price, TaxRate, ReorderLevel, ReorderQuantity, IsActive";
    private const string MovementCols = "Sku, Quantity, Type, UnitCost, Timestamp, Reference";
    private readonly Func<DbConnection> _connect;

    public SqlServerStore(Func<DbConnection> connect) => _connect = connect;

    // ---- products ----

    public IReadOnlyList<Product> All() => Query($"SELECT {ProductCols} FROM dbo.Product ORDER BY Sku", null, ReadProduct);

    public Product? BySku(string sku) =>
        Query($"SELECT {ProductCols} FROM dbo.Product WHERE Sku = @v", c => P(c, "@v", sku), ReadProduct).FirstOrDefault();

    public Product? ByBarcode(string barcode) =>
        Query($"SELECT {ProductCols} FROM dbo.Product WHERE Barcode = @v", c => P(c, "@v", barcode), ReadProduct).FirstOrDefault();

    public void Save(Product p) => Execute("""
        MERGE dbo.Product AS t USING (SELECT @sku AS Sku) AS s ON t.Sku = s.Sku
        WHEN MATCHED THEN UPDATE SET Name = @name, Category = @cat, Barcode = @bc, Price = @price, TaxRate = @tax,
            ReorderLevel = @lvl, ReorderQuantity = @qty, IsActive = @active
        WHEN NOT MATCHED THEN INSERT (Sku, Name, Category, Barcode, Price, TaxRate, ReorderLevel, ReorderQuantity, IsActive)
            VALUES (@sku, @name, @cat, @bc, @price, @tax, @lvl, @qty, @active);
        """, c =>
    {
        P(c, "@sku", p.Sku); P(c, "@name", p.Name); P(c, "@cat", p.Category);
        P(c, "@bc", p.Barcode.Length == 0 ? null : p.Barcode); P(c, "@price", p.Price); P(c, "@tax", p.TaxRate);
        P(c, "@lvl", p.ReorderLevel); P(c, "@qty", p.ReorderQuantity); P(c, "@active", p.IsActive);
    });

    // ---- stock ledger ----

    public void Append(IEnumerable<StockMovement> movements)
    {
        using var conn = Open();
        using var tx = conn.BeginTransaction();
        foreach (var m in movements) InsertMovement(conn, tx, m);
        tx.Commit();
    }

    public IReadOnlyList<StockMovement> ForSku(string sku) =>
        Query($"SELECT {MovementCols} FROM dbo.StockMovement WHERE Sku = @v ORDER BY MovementId",
            c => P(c, "@v", sku), ReadMovement);

    IReadOnlyList<StockMovement> IStockLedger.All() =>
        Query($"SELECT {MovementCols} FROM dbo.StockMovement ORDER BY MovementId", null, ReadMovement);

    // ---- sales ----

    /// <summary>Header, lines and payments in one transaction.</summary>
    public void Add(Sale s)
    {
        using var conn = Open();
        using var tx = conn.BeginTransaction();
        Exec(conn, tx, """
            INSERT dbo.Sale (ReceiptNo, Timestamp, Kind, OriginalReceiptNo, Cashier, Note, RoundOff)
            VALUES (@no, @ts, @kind, @orig, @cashier, @note, @round)
            """, c =>
        {
            P(c, "@no", s.ReceiptNo); P(c, "@ts", s.Timestamp, DbType.DateTime2); P(c, "@kind", (byte)s.Kind);
            P(c, "@orig", s.OriginalReceiptNo); P(c, "@cashier", s.Cashier); P(c, "@note", s.Note); P(c, "@round", s.RoundOff);
        });
        for (var i = 0; i < s.Lines.Count; i++)
        {
            var l = s.Lines[i];
            Exec(conn, tx, """
                INSERT dbo.SaleLine (ReceiptNo, LineNo, Sku, Name, Category, Quantity, UnitPrice, TaxRate, Discount, TaxableValue, Tax, UnitCost)
                VALUES (@no, @line, @sku, @name, @cat, @qty, @price, @rate, @disc, @taxable, @tax, @cost)
                """, c =>
            {
                P(c, "@no", s.ReceiptNo); P(c, "@line", i + 1); P(c, "@sku", l.Sku); P(c, "@name", l.Name);
                P(c, "@cat", l.Category); P(c, "@qty", l.Quantity); P(c, "@price", l.UnitPrice); P(c, "@rate", l.TaxRate);
                P(c, "@disc", l.Discount); P(c, "@taxable", l.TaxableValue); P(c, "@tax", l.Tax); P(c, "@cost", l.UnitCost);
            });
        }
        for (var i = 0; i < s.Payments.Count; i++)
        {
            var p = s.Payments[i];
            Exec(conn, tx, "INSERT dbo.SalePayment (ReceiptNo, PaymentNo, Method, Amount) VALUES (@no, @n, @m, @a)", c =>
            {
                P(c, "@no", s.ReceiptNo); P(c, "@n", i + 1); P(c, "@m", (byte)p.Method); P(c, "@a", p.Amount);
            });
        }
        tx.Commit();
    }

    public Sale? ByReceipt(string receiptNo) => LoadSales("s.ReceiptNo = @a", c => P(c, "@a", receiptNo)).FirstOrDefault();

    public IReadOnlyList<Sale> Between(DateTime from, DateTime toExclusive) =>
        LoadSales("s.Timestamp >= @a AND s.Timestamp < @b", c =>
        {
            P(c, "@a", from, DbType.DateTime2);
            P(c, "@b", toExclusive, DbType.DateTime2);
        });

    public IReadOnlyList<Sale> ReturnsFor(string receiptNo) =>
        LoadSales("s.OriginalReceiptNo = @a", c => P(c, "@a", receiptNo));

    public int LastSequence(DateOnly day)
    {
        var last = Query("SELECT MAX(ReceiptNo) FROM dbo.Sale WHERE ReceiptNo LIKE @p",
            c => P(c, "@p", ReceiptNumbers.Prefix(day) + "%"), r => r.IsDBNull(0) ? null : r.GetString(0)).FirstOrDefault();
        return last is null ? 0 : ReceiptNumbers.Sequence(last);
    }

    private List<Sale> LoadSales(string where, Action<DbCommand> bind)
    {
        var headers = Query($"""
            SELECT s.ReceiptNo, s.Timestamp, s.Kind, s.OriginalReceiptNo, s.Cashier, s.Note, s.RoundOff
            FROM dbo.Sale s WHERE {where} ORDER BY s.Timestamp
            """, bind, r => new Sale
        {
            ReceiptNo = r.GetString(0), Timestamp = r.GetDateTime(1), Kind = (SaleKind)r.GetByte(2),
            OriginalReceiptNo = r.IsDBNull(3) ? null : r.GetString(3), Cashier = r.GetString(4), Note = r.GetString(5),
            RoundOff = r.GetDecimal(6),
        });
        if (headers.Count == 0) return headers;

        var lines = Query($"""
            SELECT l.ReceiptNo, l.Sku, l.Name, l.Category, l.Quantity, l.UnitPrice, l.TaxRate, l.Discount, l.TaxableValue, l.Tax, l.UnitCost
            FROM dbo.SaleLine l JOIN dbo.Sale s ON s.ReceiptNo = l.ReceiptNo WHERE {where} ORDER BY l.ReceiptNo, l.LineNo
            """, bind, r => (No: r.GetString(0), Line: new SaleLine
        {
            Sku = r.GetString(1), Name = r.GetString(2), Category = r.GetString(3), Quantity = r.GetInt32(4),
            UnitPrice = r.GetDecimal(5), TaxRate = r.GetDecimal(6), Discount = r.GetDecimal(7),
            TaxableValue = r.GetDecimal(8), Tax = r.GetDecimal(9), UnitCost = r.GetDecimal(10),
        })).ToLookup(x => x.No, x => x.Line);

        var pays = Query($"""
            SELECT p.ReceiptNo, p.Method, p.Amount FROM dbo.SalePayment p JOIN dbo.Sale s ON s.ReceiptNo = p.ReceiptNo
            WHERE {where} ORDER BY p.ReceiptNo, p.PaymentNo
            """, bind, r => (No: r.GetString(0), Pay: new Payment((PaymentMethod)r.GetByte(1), r.GetDecimal(2))))
            .ToLookup(x => x.No, x => x.Pay);

        return headers.Select(h => h with { Lines = lines[h.ReceiptNo].ToList(), Payments = pays[h.ReceiptNo].ToList() }).ToList();
    }

    // ---- plumbing ----

    private static void InsertMovement(DbConnection conn, DbTransaction tx, StockMovement m) =>
        Exec(conn, tx, $"INSERT dbo.StockMovement ({MovementCols}) VALUES (@sku, @qty, @type, @cost, @ts, @ref)", c =>
        {
            P(c, "@sku", m.Sku); P(c, "@qty", m.Quantity); P(c, "@type", (byte)m.Type); P(c, "@cost", m.UnitCost);
            P(c, "@ts", m.Timestamp, DbType.DateTime2); P(c, "@ref", m.Reference);
        });

    private static Product ReadProduct(DbDataReader r) => new()
    {
        Sku = r.GetString(0), Name = r.GetString(1), Category = r.GetString(2),
        Barcode = r.IsDBNull(3) ? "" : r.GetString(3), Price = r.GetDecimal(4), TaxRate = r.GetDecimal(5),
        ReorderLevel = r.GetInt32(6), ReorderQuantity = r.GetInt32(7), IsActive = r.GetBoolean(8),
    };

    private static StockMovement ReadMovement(DbDataReader r) => new()
    {
        Sku = r.GetString(0), Quantity = r.GetInt32(1), Type = (MovementType)r.GetByte(2),
        UnitCost = r.GetDecimal(3), Timestamp = r.GetDateTime(4), Reference = r.GetString(5),
    };

    private DbConnection Open()
    {
        var c = _connect();
        c.Open();
        return c;
    }

    private List<T> Query<T>(string sql, Action<DbCommand>? bind, Func<DbDataReader, T> read)
    {
        using var conn = Open();
        using var cmd = conn.CreateCommand();
        cmd.CommandText = sql;
        bind?.Invoke(cmd);
        using var r = cmd.ExecuteReader();
        var list = new List<T>();
        while (r.Read()) list.Add(read(r));
        return list;
    }

    private void Execute(string sql, Action<DbCommand> bind)
    {
        using var conn = Open();
        Exec(conn, null, sql, bind);
    }

    private static void Exec(DbConnection conn, DbTransaction? tx, string sql, Action<DbCommand> bind)
    {
        using var cmd = conn.CreateCommand();
        cmd.Transaction = tx;
        cmd.CommandText = sql;
        bind(cmd);
        cmd.ExecuteNonQuery();
    }

    private static void P(DbCommand cmd, string name, object? value, DbType? type = null)
    {
        var p = cmd.CreateParameter();
        p.ParameterName = name;
        p.Value = value ?? DBNull.Value;
        if (type is { } t) p.DbType = t;
        cmd.Parameters.Add(p);
    }
}
