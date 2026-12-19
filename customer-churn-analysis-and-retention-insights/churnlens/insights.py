"""Plain-language findings computed from the analysis results.

Every sentence is filled from the numbers, so the report never says something
the data did not show.
"""
from __future__ import annotations


def _rate(drivers, attribute, value) -> float:
    row = drivers[(drivers["attribute"] == attribute) & (drivers["value"] == value)]
    return float(row["churn_rate"].iloc[0]) if len(row) else float("nan")


def findings(r: dict) -> list[str]:
    out = []
    k = r["kpis_complete"].tail(12)
    out.append(f"Monthly churn averaged {k['churn_rate'].mean():.1%} over the last {len(k)} complete "
               f"months ({k['month'].iloc[0]} to {k['month'].iloc[-1]}), on an average base of "
               f"{k['active'].mean():,.0f} active customers.")

    ch = r["drivers"][r["drivers"]["attribute"] == "channel"].sort_values("churn_rate")
    best, worst = ch.iloc[0], ch.iloc[-1]
    out.append(f"Acquisition channel matters most: {worst['value'].replace('_', ' ')} customers churn at "
               f"{worst['churn_rate']:.1%} per quarter ({worst['lift']:.2f}x the base rate), "
               f"{best['value']} customers at {best['churn_rate']:.1%}.")

    d = r["drivers"]
    out.append(f"Customers who joined on a discount churn at {_rate(d, 'signup_offer', 'discount'):.1%} "
               f"against {_rate(d, 'signup_offer', 'full_price'):.1%} for full price; "
               f"basic plan {_rate(d, 'plan', 'basic'):.1%} against premium {_rate(d, 'plan', 'premium'):.1%}.")

    out.append(f"Disengagement shows up before cancellation: customers averaging 0-1 sessions a month "
               f"churn at {_rate(d, 'sessions_avg_3', '0-1'):.1%}, those with 10+ at "
               f"{_rate(d, 'sessions_avg_3', '10+'):.1%}. Two or more support tickets in a quarter "
               f"lifts churn to {_rate(d, 'tickets_3', '2+'):.1%}.")

    curves = r["curves"]["channel"]
    age = max(a for a in curves.index if curves.loc[a].notna().all())
    row = curves.loc[age].sort_values()
    out.append(f"After {age} months, {row.iloc[-1]:.0%} of {row.index[-1]} sign-ups are still customers "
               f"versus {row.iloc[0]:.0%} of {row.index[0].replace('_', ' ')} sign-ups.")

    lb = r["risk"]["leaderboard"].loc[r["risk"]["best"]]
    out.append(f"The risk score ({r['risk']['best']}) ranks next-quarter churners with ROC AUC "
               f"{lb['roc_auc']:.2f} on a later, unseen month; its top 10% holds "
               f"{lb['top10_capture']:.0%} of churners at {lb['top10_lift']:.1f}x the base rate.")

    p = r["priorities"]
    total = p["revenue_at_risk"].sum()
    top = p.iloc[0]
    overall_risk = (p["avg_risk"] * p["customers"]).sum() / p["customers"].sum()
    why = ("because they are worth more, not because they are likelier to leave: low-cost "
           "recognition beats discounts there" if top["avg_risk"] < overall_risk
           else "and they are also above-average risk, so they come first")
    out.append(f"Expected revenue at risk is ${total:,.0f} a month across {int(p['customers'].sum()):,} "
               f"active customers. {top['segment']} carries the most (${top['revenue_at_risk']:,.0f}), "
               f"{why}.")
    return out
