"""What separates customers who churn from those who stay.

Two views: churn rate per attribute band with a Wilson interval and lift over
the base rate (easy to put in front of a lifecycle team), and a logistic
regression on standardised features, read as odds ratios, which shows each
driver's effect with the others held fixed.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from .features import CATEGORICAL, NUMERIC

BANDS = {
    "tenure_months": ([-1, 2, 5, 11, np.inf], ["0-2", "3-5", "6-11", "12+"]),
    "sessions_avg_3": ([-1, 1, 4, 9, np.inf], ["0-1", "2-4", "5-9", "10+"]),
    "tickets_3": ([-1, 0, 1, np.inf], ["0", "1", "2+"]),
    "months_since_order": ([-1, 0, 2, np.inf], ["this month", "1-2", "3+"]),
}


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return centre - half, centre + half


def banded(snap: pd.DataFrame) -> pd.DataFrame:
    out = snap.copy()
    for col, (edges, labels) in BANDS.items():
        out[f"{col}_band"] = pd.cut(out[col], bins=edges, labels=labels).astype(str)
    out["signup_offer"] = np.where(out["signup_discount"] == 1, "discount", "full_price")
    return out


def churn_by_attribute(snap: pd.DataFrame) -> pd.DataFrame:
    data = banded(snap)
    base = data["churned"].mean()
    attrs = CATEGORICAL + ["signup_offer"] + [f"{c}_band" for c in BANDS]
    rows = []
    for attr in attrs:
        for value, part in data.groupby(attr):
            n, k = len(part), int(part["churned"].sum())
            lo, hi = wilson(k, n)
            rows.append({"attribute": attr.replace("_band", ""), "value": value, "customers": n,
                         "churned": k, "churn_rate": k / n, "ci_low": lo, "ci_high": hi,
                         "lift": (k / n) / base if base else float("nan")})
    return pd.DataFrame(rows)


def odds_ratios(snap: pd.DataFrame, C: float = 1.0) -> pd.DataFrame:
    """Odds ratio per one standard deviation (numeric) or vs the dropped level (categorical)."""
    X_num = pd.DataFrame(StandardScaler().fit_transform(snap[NUMERIC]), columns=NUMERIC, index=snap.index)
    X_cat = pd.get_dummies(snap[CATEGORICAL], drop_first=True, dtype=float)
    X = pd.concat([X_num, X_cat], axis=1)
    model = LogisticRegression(C=C, max_iter=2000).fit(X, snap["churned"])
    out = pd.DataFrame({"feature": X.columns, "coef": model.coef_[0]})
    out["odds_ratio"] = np.exp(out["coef"])
    return out.reindex(out["coef"].abs().sort_values(ascending=False).index).reset_index(drop=True)
