"""Data tests for the star schema, in the spirit of dbt's generic tests.

Each check returns the number of failing rows; 0 means it passed.
"""
import json
import sqlite3
from pathlib import Path

TESTS_FILE = Path(__file__).resolve().parent.parent / "models" / "tests.json"


def unique(conn, table, column):
    return conn.execute(
        f"SELECT COUNT(*) FROM (SELECT {column} FROM {table} GROUP BY {column} HAVING COUNT(*) > 1)"
    ).fetchone()[0]


def unique_combination(conn, table, columns):
    cols = ", ".join(columns)
    return conn.execute(
        f"SELECT COUNT(*) FROM (SELECT {cols} FROM {table} GROUP BY {cols} HAVING COUNT(*) > 1)"
    ).fetchone()[0]


def not_null(conn, table, column):
    return conn.execute(f"SELECT COUNT(*) FROM {table} WHERE {column} IS NULL").fetchone()[0]


def relationship(conn, table, column, target):
    parent, parent_col = target.split(".")
    return conn.execute(f"""
        SELECT COUNT(*) FROM {table} t
        LEFT JOIN {parent} p ON p.{parent_col} = t.{column}
        WHERE t.{column} IS NOT NULL AND p.{parent_col} IS NULL""").fetchone()[0]


def accepted_values(conn, table, column, values):
    marks = ", ".join("?" for _ in values)
    return conn.execute(
        f"SELECT COUNT(*) FROM {table} WHERE {column} NOT IN ({marks})", values).fetchone()[0]


def reconcile_revenue(conn):
    """Net revenue in the fact table must match the same sum over the raw legacy rows.

    fact_sales rounds each line to 2 decimals, so the totals may differ by up to
    half a cent per line; anything beyond that is a real mismatch.
    """
    legacy, lines = conn.execute("""
        SELECT SUM(
            CAST(REPLACE(REPLACE(unit_price, '$', ''), ',', '') AS REAL) * qty
            * (1 - COALESCE(discount_pct, 0) / 100.0)), COUNT(*)
        FROM legacy_orders""").fetchone()
    star = conn.execute("SELECT SUM(net_amount) FROM fact_sales").fetchone()[0]
    return 0 if abs((legacy or 0) - (star or 0)) <= 0.005 * lines else 1


def run_checks(conn: sqlite3.Connection, tests_file: Path = TESTS_FILE) -> list:
    """Run every configured test; returns [(test name, failures)]."""
    spec = json.loads(tests_file.read_text())
    results = []
    for table, tests in spec.items():
        for col in tests.get("unique", []):
            results.append((f"unique {table}.{col}", unique(conn, table, col)))
        for cols in tests.get("unique_combination", []):
            results.append((f"unique {table}({', '.join(cols)})", unique_combination(conn, table, cols)))
        for col in tests.get("not_null", []):
            results.append((f"not_null {table}.{col}", not_null(conn, table, col)))
        for col, target in tests.get("relationships", {}).items():
            results.append((f"relationship {table}.{col} -> {target}", relationship(conn, table, col, target)))
        for col, values in tests.get("accepted_values", {}).items():
            results.append((f"accepted_values {table}.{col}", accepted_values(conn, table, col, values)))
    results.append(("reconcile net revenue legacy_orders = fact_sales", reconcile_revenue(conn)))
    return results
