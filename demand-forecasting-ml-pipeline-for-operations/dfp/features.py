"""Feature engineering for one-step-ahead demand models.

Every history feature is computed from values strictly before the row's date
(the series is shifted by one day before any rolling window), so the same
function serves training and recursive forecasting without leaking the target.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

LAGS = (1, 7, 14, 28)
WINDOWS = (7, 28)
KEYS = ["site", "sku"]

CALENDAR = ["dow", "month", "doy_sin", "doy_cos", "is_weekend"]
DRIVERS = ["promo", "holiday", "price_ratio"]


def lag_names() -> list[str]:
    names = [f"lag_{k}" for k in LAGS]
    for w in WINDOWS:
        names += [f"roll_mean_{w}", f"roll_std_{w}"]
    return names + ["same_dow_mean_4"]


FEATURES = CALENDAR + DRIVERS + lag_names() + ["site_code", "sku_code"]


def add_calendar(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    d = out["date"].dt
    out["dow"] = d.dayofweek
    out["month"] = d.month
    doy = d.dayofyear
    out["doy_sin"] = np.sin(2 * np.pi * doy / 365.25)
    out["doy_cos"] = np.cos(2 * np.pi * doy / 365.25)
    out["is_weekend"] = (out["dow"] >= 5).astype(int)
    return out


def add_drivers(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    # price relative to the series' regular (most common) price
    regular = out.groupby(KEYS)["price"].transform("max")
    out["price_ratio"] = out["price"] / regular
    return out


def add_history(df: pd.DataFrame, target: str = "units") -> pd.DataFrame:
    out = df.sort_values(KEYS + ["date"]).copy()
    g = out.groupby(KEYS, sort=False)[target]
    for k in LAGS:
        out[f"lag_{k}"] = g.shift(k)
    shifted = g.shift(1)
    sg = shifted.groupby([out[k] for k in KEYS], sort=False)
    for w in WINDOWS:
        out[f"roll_mean_{w}"] = sg.transform(lambda s, w=w: s.rolling(w, min_periods=w).mean())
        out[f"roll_std_{w}"] = sg.transform(lambda s, w=w: s.rolling(w, min_periods=w).std())
    out["same_dow_mean_4"] = (out["lag_7"] + out["lag_14"] + g.shift(21) + out["lag_28"]) / 4
    return out


def add_codes(df: pd.DataFrame, categories: dict | None = None) -> tuple[pd.DataFrame, dict]:
    """Integer codes for site and SKU, stable between training and forecasting."""
    out = df.copy()
    categories = categories or {k: sorted(out[k].unique()) for k in KEYS}
    for k in KEYS:
        out[f"{k}_code"] = pd.Categorical(out[k], categories=categories[k]).codes
    return out, categories


def build_features(df: pd.DataFrame, categories: dict | None = None) -> tuple[pd.DataFrame, dict]:
    out = add_history(add_drivers(add_calendar(df)))
    out, categories = add_codes(out, categories)
    return out, categories


def training_rows(features: pd.DataFrame) -> pd.DataFrame:
    """Drop the warm-up rows that do not yet have a full history."""
    return features.dropna(subset=lag_names()).reset_index(drop=True)
