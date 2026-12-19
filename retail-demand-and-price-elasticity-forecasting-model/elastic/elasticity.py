"""Own-price elasticity per product.

Model: units ~ Poisson(mu), log mu = X b. The coefficient on log(price) is the
elasticity: a 1% price rise changes expected units by beta %. Poisson
regression on raw counts is used instead of OLS on log(units), which is
biased when counts are small and cannot take log(0).

`controls=True` adds what moves demand besides price: store, day of week,
season (Fourier terms), holidays, in-store display and a linear trend.
`controls=False` is the naive "sales vs price" fit, kept for comparison:
promotions here are timed for busy weeks, so it confuses seasonal demand
with price response.

Standard errors come from the inverse Fisher information (X' diag(mu) X)^-1,
computed directly because statsmodels is not installed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import PoissonRegressor

CONTROL_COLUMNS = ["display", "holiday", "pre_holiday", "doy_sin1", "doy_cos1", "doy_sin2", "doy_cos2"]


def design(df: pd.DataFrame, controls: bool = True) -> pd.DataFrame:
    X = pd.DataFrame({"log_price": np.log(df["price"].to_numpy())}, index=df.index)
    stores = pd.get_dummies(df["store"], prefix="store", drop_first=True, dtype=float)
    X = X.join(stores)
    if controls:
        X = X.join(df[CONTROL_COLUMNS].astype(float))
        X = X.join(pd.get_dummies(df["date"].dt.dayofweek, prefix="dow", drop_first=True, dtype=float))
        X["trend"] = (df["date"] - df["date"].min()).dt.days / 365.0
    return X


def fit_poisson(X: pd.DataFrame, y: np.ndarray, max_iter: int = 1000):
    """Unpenalized Poisson GLM. Returns (coefficients incl. intercept, standard errors)."""
    model = PoissonRegressor(alpha=0.0, max_iter=max_iter, tol=1e-8).fit(X.to_numpy(), y)
    Xc = np.column_stack([np.ones(len(X)), X.to_numpy()])
    coef = np.r_[model.intercept_, model.coef_]
    mu = np.exp(Xc @ coef)
    info = Xc.T @ (Xc * mu[:, None])
    se = np.sqrt(np.diag(np.linalg.pinv(info)))
    names = ["intercept", *X.columns]
    return pd.Series(coef, index=names), pd.Series(se, index=names)


def estimate(df: pd.DataFrame, controls: bool = True) -> pd.DataFrame:
    """One row per product: elasticity, standard error and a 95% interval."""
    rows = []
    for product, g in df.groupby("product", sort=True):
        coef, se = fit_poisson(design(g, controls), g["units"].to_numpy())
        b, s = coef["log_price"], se["log_price"]
        rows.append({"product": product, "elasticity": b, "se": s,
                     "ci_low": b - 1.96 * s, "ci_high": b + 1.96 * s, "n": len(g)})
    return pd.DataFrame(rows)


def compare_to_truth(est: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    m = est.merge(products[["product", "category", "true_elasticity"]], on="product")
    m["error"] = m["elasticity"] - m["true_elasticity"]
    m["covered"] = (m["ci_low"] <= m["true_elasticity"]) & (m["true_elasticity"] <= m["ci_high"])
    return m
