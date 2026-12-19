"""Recursive multi-step forecasting.

The models are one-step-ahead: to forecast day t+2 they need the value at t+1,
so each day's prediction is written back into the working frame before the
features for the next day are built.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .features import FEATURES, LAGS, WINDOWS, build_features

# enough history for the longest lag/window plus the 4-week same-weekday mean
HISTORY_DAYS = max(max(LAGS), max(WINDOWS)) + 7


def recursive_forecast(model, history: pd.DataFrame, future: pd.DataFrame,
                       categories: dict) -> pd.DataFrame:
    """Forecast every (date, site, sku) row in `future` from `history`.

    `future` holds the known drivers (price, promo, holiday) but no units.
    Returns `future` with a `forecast` column.
    """
    origin = history["date"].max()
    tail = history[history["date"] > origin - pd.Timedelta(days=HISTORY_DAYS)]
    work = pd.concat([tail, future.assign(units=np.nan)], ignore_index=True)
    is_future = work["date"] > origin

    for day in sorted(work.loc[is_future, "date"].unique()):
        feats, _ = build_features(work, categories)
        rows = feats[feats["date"] == day]
        pred = np.clip(model.predict(rows[FEATURES]), 0, None)
        work.loc[rows.index, "units"] = pred

    out = future.copy()
    keyed = work.loc[is_future, ["date", "site", "sku", "units"]].rename(columns={"units": "forecast"})
    return out.merge(keyed, on=["date", "site", "sku"], how="left")
