"""RFM-style scoring and named lifecycle segments.

R comes from months since the last add-on order (fixed, explainable bins), F
from average monthly sessions and M from 3-month revenue (both quintiles within
the snapshot). The segment rules are deliberately simple so a lifecycle team
can reason about who lands where.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SEGMENT_ORDER = ["New", "Champions", "Loyal", "Needs attention", "At risk", "Hibernating", "Steady"]


def _quintile(values: pd.Series) -> pd.Series:
    ranks = values.rank(method="first", pct=True)
    return np.ceil(ranks * 5).clip(1, 5).astype(int)


def rfm_scores(snap: pd.DataFrame) -> pd.DataFrame:
    out = snap.copy()
    out["r_score"] = pd.cut(out["months_since_order"], bins=[-1, 0, 1, 2, 5, np.inf],
                            labels=[5, 4, 3, 2, 1]).astype(int)
    out["f_score"] = _quintile(out["sessions_avg_3"])
    out["m_score"] = _quintile(out["revenue_3"])
    return out


def assign_segment(row) -> str:
    r, f, m = row["r_score"], row["f_score"], row["m_score"]
    if row["tenure_months"] <= 2:
        return "New"
    if r >= 4 and f >= 4 and m >= 4:
        return "Champions"
    if r >= 3 and f >= 3:
        return "Loyal"
    if r >= 3 and f <= 2:
        return "Needs attention"
    if r <= 2 and m >= 3:
        return "At risk"
    if r <= 2:
        return "Hibernating"
    return "Steady"


def segment(snap: pd.DataFrame) -> pd.DataFrame:
    out = rfm_scores(snap)
    out["segment"] = pd.Categorical(out.apply(assign_segment, axis=1), categories=SEGMENT_ORDER)
    return out


def segment_summary(seg: pd.DataFrame) -> pd.DataFrame:
    """Size, churn rate and value per segment for a labelled snapshot."""
    g = seg.groupby("segment", observed=True)
    out = pd.DataFrame({
        "customers": g.size(),
        "share": g.size() / len(seg),
        "churn_rate": g["churned"].mean(),
        "monthly_revenue": g["revenue_3"].mean() / 3,
        "avg_sessions": g["sessions_avg_3"].mean(),
        "avg_tickets_3": g["tickets_3"].mean(),
    })
    out["monthly_revenue_lost"] = g.apply(
        lambda p: (p["revenue_3"] / 3 * p["churned"]).sum(), include_groups=False)
    return out.reset_index()
