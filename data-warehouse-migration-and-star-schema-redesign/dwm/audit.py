"""Profile the legacy tables before migrating them.

For every legacy_* table: row count, and per column the null rate, distinct
count and a few sample values. Also flags the known problems we design the
staging layer around: duplicate business keys and mixed date formats.
"""
import sqlite3

KEYS = {
    "legacy_customers": ["customer_code"],
    "legacy_products": ["sku"],
    "legacy_orders": ["order_ref", "order_line"],
}
DATE_COLUMNS = {"legacy_orders": "order_date", "legacy_customers": "created"}


def legacy_tables(conn):
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'legacy_%' ORDER BY name")
    return [r[0] for r in rows]


def profile_table(conn, table):
    total = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    columns = [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
    stats = []
    for col in columns:
        nulls, distinct = conn.execute(
            f"SELECT SUM({col} IS NULL), COUNT(DISTINCT {col}) FROM {table}").fetchone()
        samples = [r[0] for r in conn.execute(
            f"SELECT DISTINCT {col} FROM {table} WHERE {col} IS NOT NULL LIMIT 3")]
        stats.append({
            "column": col,
            "null_pct": round(100.0 * (nulls or 0) / total, 1) if total else 0.0,
            "distinct": distinct,
            "samples": samples,
        })
    return {"table": table, "rows": total, "columns": stats}


def duplicate_keys(conn, table):
    key = ", ".join(KEYS[table])
    return conn.execute(
        f"SELECT COUNT(*) FROM (SELECT {key} FROM {table} GROUP BY {key} HAVING COUNT(*) > 1)"
    ).fetchone()[0]


def date_formats(conn, table, column):
    return dict(conn.execute(f"""
        SELECT CASE WHEN {column} LIKE '____-__-__' THEN 'YYYY-MM-DD'
                    WHEN {column} LIKE '__/__/____' THEN 'DD/MM/YYYY'
                    ELSE 'other' END AS fmt,
               COUNT(*)
        FROM {table} GROUP BY fmt ORDER BY fmt"""))


def audit(conn: sqlite3.Connection) -> dict:
    report = {}
    for table in legacy_tables(conn):
        info = profile_table(conn, table)
        if table in KEYS:
            info["duplicate_keys"] = duplicate_keys(conn, table)
        if table in DATE_COLUMNS:
            info["date_formats"] = date_formats(conn, table, DATE_COLUMNS[table])
        report[table] = info
    return report


def to_markdown(report: dict) -> str:
    lines = ["# Legacy schema audit", ""]
    for table, info in report.items():
        lines += [f"## {table}", "", f"Rows: **{info['rows']}**", ""]
        if "duplicate_keys" in info:
            lines.append(f"Duplicate business keys: **{info['duplicate_keys']}**")
        if "date_formats" in info:
            fmts = ", ".join(f"{k}: {v}" for k, v in info["date_formats"].items())
            lines.append(f"Date formats: {fmts}")
        lines += ["", "| column | null % | distinct | samples |", "|---|---|---|---|"]
        for c in info["columns"]:
            samples = ", ".join(str(s) for s in c["samples"])
            lines.append(f"| {c['column']} | {c['null_pct']} | {c['distinct']} | {samples} |")
        lines.append("")
    return "\n".join(lines)
