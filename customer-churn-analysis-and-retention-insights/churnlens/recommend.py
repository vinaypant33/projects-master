"""Turn risk scores and segments into a prioritised retention plan.

Each at-risk customer gets one next-best action from transparent rules, and
segments are ranked by the monthly revenue expected to walk out of the door
(risk x monthly revenue), so a small team knows where to start.
"""
from __future__ import annotations

import pandas as pd

PLAYBOOK = {
    "service_recovery": "Call within 48h, resolve the open issue, credit one month if it was our fault",
    "re_engagement": "Personalised content and a usage nudge; pause option instead of cancel",
    "onboarding": "Onboarding check-in in the first 60 days; show the three most used features",
    "plan_fit": "Offer the annual plan or a right-sized plan before the discount ends",
    "vip_outreach": "Account-manager call; early access or loyalty perk",
    "lifecycle_email": "Standard lifecycle email series; no paid incentive",
}

SEGMENT_PLAYS = {
    "New": "onboarding",
    "Champions": "vip_outreach",
    "Loyal": "lifecycle_email",
    "Needs attention": "re_engagement",
    "At risk": "vip_outreach",
    "Hibernating": "re_engagement",
    "Steady": "lifecycle_email",
}


def next_best_action(row) -> str:
    """First matching rule wins; ordered by how directly the action addresses the cause."""
    if row["tickets_3"] >= 2:
        return "service_recovery"
    if row["sessions_avg_3"] <= 1:
        return "re_engagement"
    if row["tenure_months"] <= 2:
        return "onboarding"
    if row["plan"] == "basic" and row["signup_discount"] == 1:
        return "plan_fit"
    if row["revenue_3"] / 3 >= 60:
        return "vip_outreach"
    return "lifecycle_email"


def plan(scored: pd.DataFrame) -> pd.DataFrame:
    """`scored` needs the snapshot columns plus `segment` and `risk`."""
    out = scored.copy()
    out["monthly_revenue"] = out["revenue_3"] / 3
    out["revenue_at_risk"] = out["risk"] * out["monthly_revenue"]
    out["action"] = out.apply(next_best_action, axis=1)
    return out


def segment_priorities(planned: pd.DataFrame) -> pd.DataFrame:
    g = planned.groupby("segment", observed=True)
    out = pd.DataFrame({
        "customers": g.size(),
        "avg_risk": g["risk"].mean(),
        "expected_churners": g["risk"].sum(),
        "monthly_revenue": g["monthly_revenue"].sum(),
        "revenue_at_risk": g["revenue_at_risk"].sum(),
    }).reset_index()
    out["play"] = out["segment"].map(SEGMENT_PLAYS)
    out["play_detail"] = out["play"].map(PLAYBOOK)
    return out.sort_values("revenue_at_risk", ascending=False).reset_index(drop=True)


def target_list(planned: pd.DataFrame, top: int = 200, min_risk: float = 0.0) -> pd.DataFrame:
    cols = ["customer_id", "segment", "plan", "channel", "tenure_months", "risk",
            "monthly_revenue", "revenue_at_risk", "action"]
    picked = planned[planned["risk"] >= min_risk].nlargest(top, "revenue_at_risk")
    return picked[cols].reset_index(drop=True)


def action_mix(targets: pd.DataFrame) -> pd.DataFrame:
    out = targets.groupby("action").agg(customers=("customer_id", "size"),
                                        revenue_at_risk=("revenue_at_risk", "sum")).reset_index()
    out["detail"] = out["action"].map(PLAYBOOK)
    return out.sort_values("revenue_at_risk", ascending=False).reset_index(drop=True)
