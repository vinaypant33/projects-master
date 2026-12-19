"""Forecast accuracy metrics used for model selection and reporting.

WAPE (sum of absolute errors over sum of actuals) is the headline number: it
is stable on low-volume series where MAPE blows up, and it reads directly as
"share of volume we got wrong".
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def wape(actual, forecast) -> float:
    actual, forecast = np.asarray(actual, float), np.asarray(forecast, float)
    total = np.abs(actual).sum()
    return float(np.abs(actual - forecast).sum() / total) if total else float("nan")


def mae(actual, forecast) -> float:
    return float(np.mean(np.abs(np.asarray(actual, float) - np.asarray(forecast, float))))


def rmse(actual, forecast) -> float:
    return float(np.sqrt(np.mean((np.asarray(actual, float) - np.asarray(forecast, float)) ** 2)))


def bias(actual, forecast) -> float:
    """Positive = over-forecast, as a share of actual volume."""
    actual, forecast = np.asarray(actual, float), np.asarray(forecast, float)
    total = actual.sum()
    return float((forecast - actual).sum() / total) if total else float("nan")


def summarize(actual, forecast) -> dict:
    return {
        "wape": wape(actual, forecast),
        "mae": mae(actual, forecast),
        "rmse": rmse(actual, forecast),
        "bias": bias(actual, forecast),
    }


def by_group(df: pd.DataFrame, group: list[str], actual="units", forecast="forecast") -> pd.DataFrame:
    rows = []
    for key, part in df.groupby(group):
        key = key if isinstance(key, tuple) else (key,)
        rows.append({**dict(zip(group, key)), **summarize(part[actual], part[forecast])})
    return pd.DataFrame(rows)
