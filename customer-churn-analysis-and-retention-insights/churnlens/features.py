"""Per-customer snapshot at a cutoff month, with a forward-looking churn label.

Features use activity up to and including the cutoff month only. The label is
whether the customer cancels in the `horizon` months after the cutoff, so a
model trained on one cutoff can be validated on a later one.
"""
from __future__ import annotations

import sqlite3

import numpy as np
import pandas as pd

from .db import table

NUMERIC = ["tenure_months", "monthly_fee", "sessions_m0", "sessions_avg_3", "sessions_trend",
           "orders_3", "revenue_3", "months_since_order", "tickets_3", "discount_months_3",
           "lifetime_revenue", "signup_discount"]
CATEGORICAL = ["plan", "channel", "region"]


def _months_between(later: pd.Series, earlier: pd.Series) -> pd.Series:
    return (later.dt.year - earlier.dt.year) * 12 + (later.dt.month - earlier.dt.month)


def label_window(cutoff: str, horizon: int) -> tuple[str, str]:
    start = pd.Period(cutoff, "M") + 1
    return str(start), str(start + horizon - 1)


def snapshot(conn: sqlite3.Connection, cutoff: str, horizon: int = 3) -> pd.DataFrame:
    cut = pd.Period(cutoff, "M")
    customers = table(conn, "customers")
    activity = table(conn, "activity_monthly")
    cancels = table(conn, "cancellations")

    activity["period"] = pd.PeriodIndex(activity["month"], freq="M")
    cancels["cancel_month"] = pd.PeriodIndex(pd.to_datetime(cancels["cancel_date"]), freq="M")
    customers["signup_month"] = pd.PeriodIndex(pd.to_datetime(customers["signup_date"]), freq="M")

    # the base: active in the cutoff month and not cancelled by its end
    active_now = set(activity.loc[activity["period"] == cut, "customer_id"])
    gone = set(cancels.loc[cancels["cancel_month"] <= cut, "customer_id"])
    base = customers[customers["customer_id"].isin(active_now - gone)].copy()

    hist = activity[activity["period"] <= cut]
    hist = hist.assign(lag=(cut - hist["period"]).map(lambda d: d.n))
    recent = hist[hist["lag"] <= 2]
    prior = hist[(hist["lag"] >= 1) & (hist["lag"] <= 3)]

    agg = pd.DataFrame({
        "sessions_m0": hist[hist["lag"] == 0].set_index("customer_id")["sessions"],
        "sessions_avg_3": recent.groupby("customer_id")["sessions"].mean(),
        "sessions_prior": prior.groupby("customer_id")["sessions"].mean(),
        "orders_3": recent.groupby("customer_id")["orders"].sum(),
        "revenue_3": recent.groupby("customer_id")["revenue"].sum(),
        "tickets_3": recent.groupby("customer_id")["support_tickets"].sum(),
        "discount_months_3": recent.groupby("customer_id")["used_discount"].sum(),
        "lifetime_revenue": hist.groupby("customer_id")["revenue"].sum(),
        "last_order_lag": hist[hist["orders"] > 0].groupby("customer_id")["lag"].min(),
    })
    out = base.merge(agg, left_on="customer_id", right_index=True, how="left")
    out["tenure_months"] = out["signup_month"].map(lambda p: (cut - p).n)
    # first month after sign-up has no prior window: treat the trend as flat
    out["sessions_trend"] = np.where(out["sessions_prior"].notna(),
                                     (out["sessions_m0"] + 1) / (out["sessions_prior"] + 1), 1.0)
    out["months_since_order"] = out["last_order_lag"].fillna(out["tenure_months"] + 1)

    first, last = label_window(cutoff, horizon)
    churners = cancels[(cancels["cancel_month"] >= pd.Period(first, "M"))
                       & (cancels["cancel_month"] <= pd.Period(last, "M"))]
    out["churned"] = out["customer_id"].isin(churners["customer_id"]).astype(int)
    out["cutoff"] = cutoff
    cols = ["customer_id", "cutoff", *CATEGORICAL, *NUMERIC, "churned"]
    return out[cols].reset_index(drop=True)
