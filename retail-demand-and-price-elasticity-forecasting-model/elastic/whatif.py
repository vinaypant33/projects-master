"""What-if pricing with a fitted demand model.

`reprice` changes the planned price of forecast rows and recomputes the price
features consistently; `implied_elasticity` measures how the model's forecast
reacts to a small price change (a finite-difference elasticity). Comparing it
with the regression estimate shows whether the forecaster has learned a
believable price response or mostly leans on lags and seasonality.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def reprice(rows: pd.DataFrame, pct: float) -> pd.DataFrame:
    """Rows with price multiplied by (1 + pct); display flags are left as planned."""
    out = rows.copy()
    out["price"] = out["price"] * (1 + pct)
    out["log_price"] = np.log(out["price"])
    out["log_rel_price"] = np.log(out["price"] / out["ref_price"])
    out["discount"] = (1 - out["price"] / out["ref_price"]).clip(lower=0)
    return out


def implied_elasticity(model, rows: pd.DataFrame, eps: float = 0.05) -> pd.Series:
    """Arc elasticity of total forecast units per product for a +/- eps price change."""
    up = model.predict(reprice(rows, eps))
    down = model.predict(reprice(rows, -eps))
    totals = pd.DataFrame({"product": rows["product"].to_numpy(), "up": up, "down": down})
    g = totals.groupby("product")[["up", "down"]].sum()
    return np.log(g["up"] / g["down"]) / np.log((1 + eps) / (1 - eps))


def scenario(model, rows: pd.DataFrame, pct: float, unit_cost: pd.Series) -> pd.DataFrame:
    """Forecast units, revenue and profit per product at current prices and at (1 + pct)."""
    out = []
    for label, frame in (("current", rows), (f"{pct:+.0%}", reprice(rows, pct))):
        units = model.predict(frame)
        cost = frame["product"].map(unit_cost).to_numpy()
        out.append(pd.DataFrame({"product": frame["product"].to_numpy(), "scenario": label, "units": units,
                                 "revenue": units * frame["price"].to_numpy(),
                                 "profit": units * (frame["price"].to_numpy() - cost)}))
    return pd.concat(out).groupby(["product", "scenario"], sort=False).sum().unstack("scenario")
