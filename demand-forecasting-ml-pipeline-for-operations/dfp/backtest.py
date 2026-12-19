"""Rolling-origin backtest.

The last `folds * horizon` days are split into consecutive windows. For each
window the models are trained on everything before it and forecast the whole
window recursively, which is how they will be used in production.
"""
from __future__ import annotations

import pandas as pd

from .features import FEATURES, build_features, training_rows
from .forecast import recursive_forecast
from .metrics import summarize
from .models import make_model


def origins(df: pd.DataFrame, horizon: int, folds: int) -> list[pd.Timestamp]:
    last = df["date"].max()
    return [last - pd.Timedelta(days=horizon * (folds - i)) for i in range(folds)]


def fit_model(name: str, train: pd.DataFrame, params: dict | None = None):
    feats, categories = build_features(train)
    rows = training_rows(feats)
    model = make_model(name, **(params or {})).fit(rows[FEATURES], rows["units"])
    return model, categories


def backtest(df: pd.DataFrame, models: list[str], horizon: int = 28, folds: int = 3,
             params: dict | None = None) -> pd.DataFrame:
    params = params or {}
    results = []
    for fold, origin in enumerate(origins(df, horizon, folds), start=1):
        train = df[df["date"] <= origin]
        test = df[(df["date"] > origin) & (df["date"] <= origin + pd.Timedelta(days=horizon))]
        for name in models:
            model, categories = fit_model(name, train, params.get(name))
            fc = recursive_forecast(model, train, test.drop(columns="units"), categories)
            fc = fc.merge(test[["date", "site", "sku", "units"]], on=["date", "site", "sku"])
            fc["model"], fc["fold"] = name, fold
            fc["step"] = (fc["date"] - origin).dt.days
            results.append(fc)
    return pd.concat(results, ignore_index=True)


def leaderboard(predictions: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, part in predictions.groupby("model"):
        fold_wape = [summarize(p["units"], p["forecast"])["wape"] for _, p in part.groupby("fold")]
        rows.append({"model": name, **summarize(part["units"], part["forecast"]),
                     "wape_worst_fold": max(fold_wape)})
    return pd.DataFrame(rows).sort_values("wape").reset_index(drop=True)
