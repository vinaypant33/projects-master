"""Cohort retention: who is still active N months after signing up."""
from __future__ import annotations

import sqlite3

import pandas as pd

from .db import run_query


def _cohort_sizes(conn: sqlite3.Connection, by: str | None = None) -> pd.DataFrame:
    cols = "substr(signup_date, 1, 7) AS cohort" + (f", {by}" if by else "")
    group = "1" + (", 2" if by else "")
    if by == "signup_offer":
        cols = ("substr(signup_date, 1, 7) AS cohort, "
                "CASE signup_discount WHEN 1 THEN 'discount' ELSE 'full_price' END AS signup_offer")
    return pd.read_sql_query(f"SELECT {cols}, COUNT(*) AS size FROM customers GROUP BY {group}", conn)


def _last_month(conn: sqlite3.Connection) -> pd.Period:
    return pd.Period(conn.execute("SELECT MAX(month) FROM activity_monthly").fetchone()[0], "M")


def retention_matrix(conn: sqlite3.Connection, max_age: int = 12) -> pd.DataFrame:
    """Rows = sign-up cohort, columns = month of life, values = share still active.

    Cells the cohort has not reached yet are NaN rather than 0.
    """
    act = run_query(conn, "cohort_activity").groupby(["cohort", "age"])["active"].sum().reset_index()
    sizes = _cohort_sizes(conn).set_index("cohort")["size"]
    matrix = act.pivot(index="cohort", columns="age", values="active").reindex(columns=range(max_age + 1))
    matrix = matrix.div(sizes, axis=0)
    last = _last_month(conn)
    for cohort in matrix.index:
        observable = (last - pd.Period(cohort, "M")).n
        matrix.loc[cohort, matrix.columns > observable] = float("nan")
        matrix.loc[cohort, (matrix.columns <= observable) & matrix.loc[cohort].isna()] = 0.0
    matrix.insert(0, "size", sizes.reindex(matrix.index))
    return matrix


def retention_curves(conn: sqlite3.Connection, by: str, max_age: int = 12) -> pd.DataFrame:
    """Pooled retention by month of life for each value of `by`.

    For age k only cohorts that have reached age k count, so young cohorts do
    not drag the tail of the curve down.
    """
    if by not in ("channel", "plan", "signup_offer"):
        raise ValueError("by must be channel, plan or signup_offer")
    act = run_query(conn, "cohort_activity").groupby(["cohort", by, "age"])["active"].sum().reset_index()
    sizes = _cohort_sizes(conn, by)
    last = _last_month(conn)
    rows = []
    for age in range(max_age + 1):
        eligible = sizes[sizes["cohort"].map(lambda c: (last - pd.Period(c, "M")).n >= age)]
        at_age = act[act["age"] == age]
        for value, part in eligible.groupby(by):
            active = at_age[(at_age[by] == value) & at_age["cohort"].isin(part["cohort"])]["active"].sum()
            rows.append({by: value, "age": age, "retention": active / part["size"].sum(),
                         "cohorts": len(part)})
    return pd.DataFrame(rows).pivot(index="age", columns=by, values="retention")
