"""Forecasting models behind one small interface: fit(X, y) and predict(X).

Baselines read their answer straight from a history feature, so they run
through exactly the same recursive forecasting loop as the learned models.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

from .features import FEATURES

CATEGORICAL = ["dow", "month", "site_code", "sku_code"]


class SeasonalNaive:
    """Same day last week."""
    name = "seasonal_naive"

    def fit(self, X: pd.DataFrame, y) -> "SeasonalNaive":
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return X["lag_7"].to_numpy(float)


class MovingAverage:
    """Mean of the last 28 days."""
    name = "moving_average"

    def fit(self, X: pd.DataFrame, y) -> "MovingAverage":
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return X["roll_mean_28"].to_numpy(float)


class _Wrapped:
    """Adapts an sklearn-style estimator to the feature frame."""
    name = "wrapped"

    def __init__(self, estimator):
        self.estimator = estimator

    def fit(self, X: pd.DataFrame, y) -> "_Wrapped":
        self.estimator.fit(X[FEATURES], np.asarray(y, float))
        return self

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return np.asarray(self.estimator.predict(X[FEATURES]), float)


class RidgeModel(_Wrapped):
    """Linear model on scaled history features and one-hot calendar/IDs."""
    name = "ridge"

    def __init__(self, alpha: float = 1.0):
        numeric = [f for f in FEATURES if f not in CATEGORICAL]
        prep = ColumnTransformer([
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL),
            ("num", StandardScaler(), numeric),
        ])
        super().__init__(make_pipeline(prep, Ridge(alpha=alpha)))


class RandomForestModel(_Wrapped):
    name = "random_forest"

    def __init__(self, n_estimators: int = 120, max_depth: int = 14, min_samples_leaf: int = 3,
                 seed: int = 0):
        super().__init__(RandomForestRegressor(
            n_estimators=n_estimators, max_depth=max_depth, min_samples_leaf=min_samples_leaf,
            n_jobs=-1, random_state=seed))


class XGBoostModel(_Wrapped):
    name = "xgboost"

    def __init__(self, n_estimators: int = 400, max_depth: int = 6, learning_rate: float = 0.05,
                 subsample: float = 0.8, colsample_bytree: float = 0.8, seed: int = 0):
        super().__init__(XGBRegressor(
            n_estimators=n_estimators, max_depth=max_depth, learning_rate=learning_rate,
            subsample=subsample, colsample_bytree=colsample_bytree, objective="reg:squarederror",
            tree_method="hist", n_jobs=4, random_state=seed))


REGISTRY = {
    "seasonal_naive": SeasonalNaive,
    "moving_average": MovingAverage,
    "ridge": RidgeModel,
    "random_forest": RandomForestModel,
    "xgboost": XGBoostModel,
}


def make_model(name: str, **params):
    if name not in REGISTRY:
        raise KeyError(f"unknown model {name!r}; choose from {sorted(REGISTRY)}")
    return REGISTRY[name](**params)


def feature_matrix(df: pd.DataFrame) -> pd.DataFrame:
    return df[FEATURES]
