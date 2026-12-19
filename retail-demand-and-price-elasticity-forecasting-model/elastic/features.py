"""Calendar, price and lag features for the demand models.

Lag features only use sales at least `horizon` days old, so a model trained
on them can forecast `horizon` days ahead with a known (planned) price.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

CALENDAR = ["dow_0", "dow_1", "dow_2", "dow_3", "dow_4", "dow_5", "dow_6",
            "doy_sin1", "doy_cos1", "doy_sin2", "doy_cos2", "holiday", "pre_holiday"]
PRICE = ["log_price", "log_rel_price", "discount", "display"]


def add_calendar(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    dow = out["date"].dt.dayofweek
    for d in range(7):
        out[f"dow_{d}"] = (dow == d).astype(float)
    doy = out["date"].dt.dayofyear.to_numpy()
    for k in (1, 2):
        out[f"doy_sin{k}"] = np.sin(2 * np.pi * k * doy / 365.25)
        out[f"doy_cos{k}"] = np.cos(2 * np.pi * k * doy / 365.25)
    out["holiday"] = out["holiday"].astype(float)
    # the three days before a holiday are busy too
    hol_dates = set(out.loc[out["holiday"] > 0, "date"])
    pre = {d - pd.Timedelta(days=k) for d in hol_dates for k in (1, 2, 3)}
    out["pre_holiday"] = out["date"].isin(pre).astype(float)
    return out


def add_price(df: pd.DataFrame, ref_window: int = 56) -> pd.DataFrame:
    """Log price, price relative to the recent regular (non-promo) price, discount depth."""
    out = df.sort_values(["store", "product", "date"]).copy()
    regular = out["price"].where(~out["display"])
    ref = (regular.groupby([out["store"], out["product"]])
           .transform(lambda s: s.rolling(ref_window, min_periods=1).max()))
    ref = ref.groupby([out["store"], out["product"]]).ffill().fillna(out["price"])
    out["ref_price"] = ref
    out["log_price"] = np.log(out["price"])
    out["log_rel_price"] = np.log(out["price"] / out["ref_price"])
    out["discount"] = (1 - out["price"] / out["ref_price"]).clip(lower=0)
    out["display"] = out["display"].astype(float)
    return out


def add_lags(df: pd.DataFrame, horizon: int = 7) -> pd.DataFrame:
    out = df.sort_values(["store", "product", "date"]).copy()
    y = np.log1p(out["units"])
    g = y.groupby([out["store"], out["product"]])
    for lag in (horizon, horizon + 7, 28):
        out[f"lag_{lag}"] = g.shift(lag)
    shifted = g.shift(horizon)
    gs = shifted.groupby([out["store"], out["product"]])
    out["roll_7"] = gs.transform(lambda s: s.rolling(7, min_periods=3).mean())
    out["roll_28"] = gs.transform(lambda s: s.rolling(28, min_periods=7).mean())
    return out


def lag_columns(horizon: int = 7) -> list[str]:
    return [f"lag_{horizon}", f"lag_{horizon + 7}", "lag_28", "roll_7", "roll_28"]


def build(df: pd.DataFrame, horizon: int = 7) -> pd.DataFrame:
    """All features; rows without a full lag history are dropped."""
    out = add_lags(add_price(add_calendar(df)), horizon)
    return out.dropna(subset=lag_columns(horizon)).reset_index(drop=True)
