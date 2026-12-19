"""Run every piece of the analysis against one database and collect the results."""
from __future__ import annotations

import sqlite3

import pandas as pd

from .cohorts import retention_curves, retention_matrix
from .db import run_query
from .drivers import churn_by_attribute, odds_ratios
from .features import snapshot
from .recommend import action_mix, plan, segment_priorities, target_list
from .risk import calibration_table, score, train_and_validate
from .segments import segment, segment_summary


def plan_cutoffs(last_month: str, horizon: int = 3, train_months: int = 5) -> dict:
    """Pick snapshot months from the last month of data.

    The last month is still open (its cancellations are not in yet), so the
    newest complete label window ends the month before it.
    """
    last = pd.Period(last_month, "M")
    valid = last - 1 - horizon
    newest_train = valid - horizon
    train = [str(newest_train - k) for k in range(train_months - 1, -1, -1)]
    drivers = [str(valid - k) for k in range(7, -1, -1)]
    return {"train": train, "valid": str(valid), "score": str(last), "drivers": drivers, "horizon": horizon}


def run(conn: sqlite3.Connection, horizon: int = 3, top_targets: int = 200) -> dict:
    last_month = conn.execute("SELECT MAX(month) FROM activity_monthly").fetchone()[0]
    cut = plan_cutoffs(last_month, horizon)

    kpis = run_query(conn, "monthly_kpis")
    complete = kpis[kpis["month"] < last_month]

    pooled = pd.concat([snapshot(conn, c, horizon) for c in cut["drivers"]], ignore_index=True)
    labelled = segment(snapshot(conn, cut["valid"], horizon))

    risk = train_and_validate(conn, cut["train"], cut["valid"], horizon)
    valid = risk["validation"]

    current = segment(snapshot(conn, cut["score"], horizon)).drop(columns="churned")
    current["risk"] = score(risk["model"], current)
    planned = plan(current)
    targets = target_list(planned, top=top_targets)

    return {
        "cutoffs": cut,
        "last_month": last_month,
        "customers": conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0],
        "kpis": kpis,
        "kpis_complete": complete,
        "segment_hazard": run_query(conn, "churn_by_segment"),
        "reasons": run_query(conn, "cancel_reasons"),
        "retention_matrix": retention_matrix(conn),
        "curves": {by: retention_curves(conn, by) for by in ("channel", "plan", "signup_offer")},
        "drivers": churn_by_attribute(pooled),
        "pooled_rows": len(pooled),
        "odds": odds_ratios(pooled),
        "segments": segment_summary(labelled),
        "risk": risk,
        "calibration": calibration_table(valid["churned"], valid[risk["best"]]),
        "current": planned,
        "priorities": segment_priorities(planned),
        "targets": targets,
        "actions": action_mix(targets),
    }
