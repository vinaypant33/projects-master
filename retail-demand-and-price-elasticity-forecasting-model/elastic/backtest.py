"""Rolling-origin backtest.

The last `n_folds` blocks of `fold_days` days are forecast one at a time; for
each block the model is trained on everything before it. Within a block every
day is forecast `horizon` days ahead (the lag features are at least that old).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .forecast import MODELS


def wape(y, yhat) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(np.abs(y - yhat).sum() / max(y.sum(), 1e-9))


def bias(y, yhat) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float((yhat - y).sum() / max(y.sum(), 1e-9))


def folds(dates: pd.Series, n_folds: int = 3, fold_days: int = 28):
    end = dates.max()
    for k in range(n_folds, 0, -1):
        start = end - pd.Timedelta(days=k * fold_days - 1)
        stop = start + pd.Timedelta(days=fold_days - 1)
        yield start, stop


def backtest(features: pd.DataFrame, models=("seasonal_naive", "ridge", "gbm"),
             n_folds: int = 3, fold_days: int = 28, horizon: int = 7) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (per-fold metrics, out-of-sample predictions)."""
    rows, preds = [], []
    for fold, (start, stop) in enumerate(folds(features["date"], n_folds, fold_days), 1):
        train = features[features["date"] < start]
        test = features[(features["date"] >= start) & (features["date"] <= stop)]
        for name in models:
            model = MODELS[name](horizon=horizon).fit(train)
            yhat = model.predict(test)
            promo = test["display"].to_numpy() > 0
            rows.append({"model": name, "fold": fold, "start": start.date(), "end": stop.date(),
                         "wape": wape(test["units"], yhat), "bias": bias(test["units"], yhat),
                         "wape_promo": wape(test["units"][promo], yhat[promo]),
                         "wape_regular": wape(test["units"][~promo], yhat[~promo])})
            preds.append(test[["date", "store", "product", "units", "display"]].assign(model=name, forecast=yhat))
    return pd.DataFrame(rows), pd.concat(preds, ignore_index=True)


def summarize(metrics: pd.DataFrame) -> pd.DataFrame:
    return metrics.groupby("model", sort=False)[["wape", "bias", "wape_promo", "wape_regular"]].mean()
