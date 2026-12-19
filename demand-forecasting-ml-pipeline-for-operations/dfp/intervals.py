"""Empirical prediction intervals from backtest errors.

Planners need a range, not just a point. The backtest already tells us how
far actuals land from the forecast, and that spread grows with the horizon, so
the quantiles of actual/forecast are taken per horizon bucket and applied to
new forecasts as multipliers.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

BUCKETS = (7, 14, 28)


def bucket(step: pd.Series, buckets=BUCKETS) -> pd.Series:
    """Ordered horizon buckets: 1-7d, 8-14d, 15d+ (ordered so tables sort by horizon)."""
    edges = [0, *buckets[:-1], np.inf]
    lows = [1, *(b + 1 for b in buckets[:-1])]
    labels = [f"{lo}-{hi}d" for lo, hi in zip(lows, buckets[:-1])] + [f"{lows[-1]}d+"]
    return pd.cut(step, bins=edges, labels=labels, ordered=True)


def fit_intervals(predictions: pd.DataFrame, lower: float = 0.1, upper: float = 0.9) -> pd.DataFrame:
    """Quantiles of actual / forecast per horizon bucket (one model's backtest)."""
    p = predictions.assign(bucket=bucket(predictions["step"]),
                           ratio=predictions["units"] / predictions["forecast"].clip(lower=1.0))
    table = p.groupby("bucket", observed=True)["ratio"].quantile([lower, upper]).unstack()
    table.columns = ["lower_mult", "upper_mult"]
    table = table.reset_index()
    table["bucket"] = table["bucket"].astype(str)
    return table


def apply_intervals(forecast: pd.DataFrame, table: pd.DataFrame, origin: pd.Timestamp) -> pd.DataFrame:
    out = forecast.copy()
    out["bucket"] = bucket((out["date"] - origin).dt.days).astype(str)
    out = out.merge(table, on="bucket", how="left")
    out["lower"] = (out["forecast"] * out["lower_mult"]).clip(lower=0)
    out["upper"] = out["forecast"] * out["upper_mult"]
    return out.drop(columns=["bucket", "lower_mult", "upper_mult"])


def coverage(predictions: pd.DataFrame, lower: float = 0.1, upper: float = 0.9) -> float:
    """Calibrate on every fold but the last, report the hit rate on the last."""
    last = predictions["fold"].max()
    calib, holdout = predictions[predictions["fold"] < last], predictions[predictions["fold"] == last]
    if calib.empty:
        raise ValueError("coverage needs at least two backtest folds")
    table = fit_intervals(calib, lower, upper)
    h = holdout.assign(bucket=bucket(holdout["step"]).astype(str)).merge(table, on="bucket")
    inside = (h["units"] >= h["forecast"] * h["lower_mult"]) & (h["units"] <= h["forecast"] * h["upper_mult"])
    return float(inside.mean())
