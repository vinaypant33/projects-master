"""Loading history and building the future calendar the forecast runs over."""
from __future__ import annotations

import pandas as pd

from .data import generate, holiday_flags

REQUIRED = ["date", "site", "sku", "units", "price", "promo", "holiday"]


def load_history(data_cfg: dict) -> pd.DataFrame:
    if data_cfg["source"] == "synthetic":
        return generate(n_skus=data_cfg["n_skus"], start=data_cfg["start"],
                        days=data_cfg["days"], seed=data_cfg["seed"])
    df = pd.read_csv(data_cfg["path"], parse_dates=["date"])
    missing = set(REQUIRED) - set(df.columns)
    if missing:
        raise ValueError(f"history file is missing columns: {sorted(missing)}")
    return df[REQUIRED].sort_values(["site", "sku", "date"]).reset_index(drop=True)


def future_frame(history: pd.DataFrame, horizon: int, promo_plan: pd.DataFrame | None = None) -> pd.DataFrame:
    """Rows for the next `horizon` days at regular price, unless a promo plan says otherwise.

    A promo plan has columns date, site, sku, price and marks those rows as promoted.
    """
    origin = history["date"].max()
    dates = pd.date_range(origin + pd.Timedelta(days=1), periods=horizon, freq="D")
    regular = history.groupby(["site", "sku"])["price"].max().rename("price").reset_index()
    future = regular.merge(pd.DataFrame({"date": dates}), how="cross")
    future["promo"] = 0
    future["holiday"] = holiday_flags(pd.DatetimeIndex(future["date"]))
    if promo_plan is not None and not promo_plan.empty:
        plan = promo_plan.assign(date=pd.to_datetime(promo_plan["date"]))
        future = future.merge(plan[["date", "site", "sku", "price"]], on=["date", "site", "sku"],
                              how="left", suffixes=("", "_promo"))
        promoted = future["price_promo"].notna()
        future.loc[promoted, "price"] = future.loc[promoted, "price_promo"]
        future.loc[promoted, "promo"] = 1
        future = future.drop(columns="price_promo")
    return future[["date", "site", "sku", "price", "promo", "holiday"]].sort_values(
        ["site", "sku", "date"]).reset_index(drop=True)
