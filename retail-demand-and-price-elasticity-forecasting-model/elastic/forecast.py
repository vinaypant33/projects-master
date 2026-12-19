"""Demand forecasting models, all predicting daily units per store and product.

Each model sees the planned price and display flag for the forecast day
(retailers know their own promotion calendar) and sales at least `horizon`
days old.

- SeasonalNaive: same weekday last week (`lag_7`), ignores price
- RidgeDemand:   ridge regression on log1p(units), with a smearing correction
                 when converting back to units
- GBMDemand:     gradient boosted trees with a Poisson loss
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

from .features import CALENDAR, PRICE, lag_columns


class SeasonalNaive:
    name = "seasonal_naive"

    def __init__(self, horizon: int = 7):
        self.horizon = horizon

    def fit(self, df: pd.DataFrame) -> "SeasonalNaive":
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return np.expm1(df[f"lag_{self.horizon}"].to_numpy())


class RidgeDemand:
    name = "ridge"

    def __init__(self, horizon: int = 7, alpha: float = 1.0):
        self.horizon = horizon
        self.alpha = alpha

    def _X(self, df: pd.DataFrame) -> pd.DataFrame:
        X = df[CALENDAR + PRICE + lag_columns(self.horizon)].astype(float)
        dummies = pd.get_dummies(df[["store", "product"]], dtype=float)
        X = pd.concat([X, dummies], axis=1)
        if hasattr(self, "columns_"):
            X = X.reindex(columns=self.columns_, fill_value=0.0)
        return X

    def fit(self, df: pd.DataFrame) -> "RidgeDemand":
        X = self._X(df)
        self.columns_ = list(X.columns)
        y = np.log1p(df["units"].to_numpy())
        self.model_ = Ridge(alpha=self.alpha).fit(X, y)
        # exp(E[log y]) underestimates E[y]; Duan's smearing factor corrects it
        resid = y - self.model_.predict(X)
        self.smear_ = float(np.mean(np.exp(resid)))
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return np.clip(np.exp(self.model_.predict(self._X(df))) * self.smear_ - 1, 0, None)


class GBMDemand:
    name = "gbm"

    def __init__(self, horizon: int = 7, max_iter: int = 300, learning_rate: float = 0.08, seed: int = 0):
        self.horizon = horizon
        self.max_iter = max_iter
        self.learning_rate = learning_rate
        self.seed = seed

    def _X(self, df: pd.DataFrame) -> pd.DataFrame:
        X = df[CALENDAR + PRICE + lag_columns(self.horizon)].astype(float).copy()
        for col in ("store", "product", "category"):
            X[col] = pd.Categorical(df[col], categories=self.categories_[col]).codes
        return X

    def fit(self, df: pd.DataFrame) -> "GBMDemand":
        self.categories_ = {c: sorted(df[c].unique()) for c in ("store", "product", "category")}
        X = self._X(df)
        cat_mask = [c in ("store", "product", "category") for c in X.columns]
        self.model_ = HistGradientBoostingRegressor(
            loss="poisson", max_iter=self.max_iter, learning_rate=self.learning_rate,
            categorical_features=cat_mask, random_state=self.seed).fit(X, df["units"])
        return self

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return self.model_.predict(self._X(df))


MODELS = {m.name: m for m in (SeasonalNaive, RidgeDemand, GBMDemand)}
