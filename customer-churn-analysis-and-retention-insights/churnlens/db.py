"""SQLite storage for the simulated warehouse and a runner for the .sql files."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd

from .simulate import Simulation, simulate

SQL_DIR = Path(__file__).resolve().parent.parent / "sql"


def connect(path: str | Path = ":memory:") -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def load(conn: sqlite3.Connection, sim: Simulation) -> None:
    conn.executescript((SQL_DIR / "schema.sql").read_text())
    conn.executescript("DELETE FROM cancellations; DELETE FROM activity_monthly; DELETE FROM customers;")
    customers = sim.customers.assign(signup_date=sim.customers["signup_date"].astype(str))
    cancels = sim.cancellations.assign(cancel_date=sim.cancellations["cancel_date"].astype(str))
    customers.to_sql("customers", conn, if_exists="append", index=False)
    sim.activity.to_sql("activity_monthly", conn, if_exists="append", index=False)
    cancels.to_sql("cancellations", conn, if_exists="append", index=False)
    conn.commit()


def build(path: str | Path = ":memory:", **sim_kwargs) -> sqlite3.Connection:
    conn = connect(path)
    load(conn, simulate(**sim_kwargs))
    return conn


def table(conn: sqlite3.Connection, name: str) -> pd.DataFrame:
    if not re.fullmatch(r"[a-z_]+", name):
        raise ValueError(f"bad table name {name!r}")
    return pd.read_sql_query(f"SELECT * FROM {name}", conn)


def query_names() -> list[str]:
    return sorted(p.stem for p in (SQL_DIR / "queries").glob("*.sql"))


def run_query(conn: sqlite3.Connection, name: str, **params) -> pd.DataFrame:
    """Run sql/queries/<name>.sql with optional named parameters."""
    path = SQL_DIR / "queries" / f"{name}.sql"
    if not path.exists():
        raise KeyError(f"no query {name!r}; available: {query_names()}")
    return pd.read_sql_query(path.read_text(), conn, params=params or None)
