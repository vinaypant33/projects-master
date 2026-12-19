"""One markdown report with every measured result on the simulated data."""
from __future__ import annotations

import pandas as pd

from .backtest import backtest, summarize
from .curves import recommendations
from .elasticity import compare_to_truth, estimate
from .features import add_calendar, build
from .forecast import GBMDemand, RidgeDemand
from .simulate import simulate
from .whatif import implied_elasticity


def build_report(seed: int = 7) -> str:
    sales, products = simulate(seed=seed)
    cal = add_calendar(sales)
    naive = compare_to_truth(estimate(cal, controls=False), products)
    good = compare_to_truth(estimate(cal, controls=True), products)
    feats = build(sales)
    metrics, _ = backtest(feats)
    summ = summarize(metrics)

    cut = feats["date"].max() - pd.Timedelta(days=27)
    train, last = feats[feats["date"] < cut], feats[feats["date"] >= cut]
    truth = products.set_index("product")["true_elasticity"]
    implied = {m.name: (implied_elasticity(m().fit(train), last) - truth).abs().mean()
               for m in (RidgeDemand, GBMDemand)}
    rec = recommendations(products, good[["product", "elasticity"]], sales)

    L = [f"# Results (simulated data, seed {seed})", "",
         f"{len(sales):,} daily rows: {products.shape[0]} products x {sales['store'].nunique()} stores x "
         f"{sales['date'].nunique()} days. Regenerate with `python -m elastic report --write`.", "",
         "## Elasticity estimates vs the true values", "",
         "| Model | MAE | Mean error | 95% CI covers truth |", "|---|---|---|---|"]
    for name, m in (("naive: price only", naive), ("Poisson with controls", good)):
        L.append(f"| {name} | {m['error'].abs().mean():.3f} | {m['error'].mean():+.3f} | "
                 f"{m['covered'].sum()}/{len(m)} |")
    L += ["", "| Product | Category | True | Estimated | SE |", "|---|---|---|---|---|"]
    for r in good.itertuples():
        L.append(f"| {r.product} | {r.category} | {r.true_elasticity:.2f} | {r.elasticity:.2f} | {r.se:.3f} |")
    L += ["", "## Demand forecast backtest", "",
          "Three 28-day folds, each day forecast 7 days ahead with the planned price.", "",
          "| Model | WAPE | Bias | WAPE promo days | WAPE regular days |", "|---|---|---|---|---|"]
    for name, r in summ.iterrows():
        L.append(f"| {name} | {r.wape:.3f} | {r.bias:+.3f} | {r.wape_promo:.3f} | {r.wape_regular:.3f} |")
    L += ["", "## Price response learned by the forecasters", "",
          "Finite-difference elasticity of each forecaster on the last 28 days, MAE against the truth:", "",
          "| Model | MAE |", "|---|---|",
          f"| Poisson regression with controls | {good['error'].abs().mean():.3f} |"]
    for name, v in implied.items():
        L.append(f"| {name} (implied) | {v:.3f} |")
    L += ["", "## Price recommendations (+/-20% guardrail)", "",
          "| Product | Price | Elasticity | Recommended | Units change | Profit change |", "|---|---|---|---|---|---|"]
    for r in rec.itertuples():
        flag = " (guardrail)" if r.at_guardrail else ""
        L.append(f"| {r.product} | {r.price:.2f} | {r.elasticity:.2f} | {r.optimal_price:.2f}{flag} | "
                 f"{r.units_change:+.0%} | {r.profit_change:+.0%} |")
    return "\n".join(L) + "\n"
