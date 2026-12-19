"""Markdown summary of a run, written next to the CSVs for planners to read."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .features import FEATURES
from .intervals import bucket
from .metrics import wape

BARS = " ▁▂▃▄▅▆▇█"


def sparkline(values) -> str:
    v = np.asarray(values, float)
    if v.size == 0 or np.ptp(v) == 0:
        return BARS[4] * v.size
    idx = np.round((v - v.min()) / np.ptp(v) * (len(BARS) - 2)).astype(int) + 1
    return "".join(BARS[i] for i in idx)


def md_table(df: pd.DataFrame, floats: str = "{:.3f}") -> str:
    head = "| " + " | ".join(map(str, df.columns)) + " |"
    rule = "|" + "|".join("---" for _ in df.columns) + "|"
    rows = []
    for rec in df.itertuples(index=False):
        rows.append("| " + " | ".join(floats.format(x) if isinstance(x, float) else str(x) for x in rec) + " |")
    return "\n".join([head, rule, *rows])


def feature_importance(model, top: int = 8) -> pd.DataFrame | None:
    est = getattr(model, "estimator", None)
    imp = getattr(est, "feature_importances_", None)
    if imp is None:
        return None
    out = pd.DataFrame({"feature": FEATURES, "importance": imp})
    return out.sort_values("importance", ascending=False).head(top).reset_index(drop=True)


def series_vs_baseline(preds: pd.DataFrame, best: str, baseline: str = "moving_average") -> pd.DataFrame | None:
    """Per-series WAPE of the selected model next to the baseline, worst first.

    A model can win overall and still lose on a few SKUs; those are the series
    a planner should eyeball before trusting the numbers.
    """
    if best == baseline or baseline not in set(preds["model"]):
        return None
    rows = []
    for (site, sku), part in preds[preds["model"].isin([best, baseline])].groupby(["site", "sku"]):
        score = {m: wape(p["units"], p["forecast"]) for m, p in part.groupby("model")}
        rows.append({"site": site, "sku": sku, best: score[best], baseline: score[baseline],
                     "gain": score[baseline] - score[best]})
    return pd.DataFrame(rows).sort_values("gain").reset_index(drop=True)


def render(result: dict) -> str:
    s = result["summary"]
    best = s["best_model"]
    preds = result["backtest"]
    best_preds = preds[preds["model"] == best]

    decay = pd.DataFrame([
        {"horizon": str(h), "wape": wape(p["units"], p["forecast"]), "rows": len(p)}
        for h, p in best_preds.groupby(bucket(best_preds["step"]), observed=True)
    ])

    fc = result["forecast"]
    weekly = (fc.assign(week=fc["date"].dt.to_period("W").dt.start_time.dt.date)
              .groupby(["site", "week"])[["forecast", "lower", "upper"]].sum().round(0).reset_index())
    trend = fc.groupby(["site", "date"])["forecast"].sum().groupby("site").apply(sparkline)

    lines = [
        "# Demand forecast run",
        "",
        f"- History: {result['history']['date'].min().date()} to {result['history']['date'].max().date()}, "
        f"{result['history'][['site', 'sku']].drop_duplicates().shape[0]} series",
        f"- Selected model: **{best}**, backtest WAPE {s['best_wape']:.3f}",
        f"- Forecast window: {s['forecast_start']} to {s['forecast_end']}",
    ]
    if s.get("interval_coverage_last_fold") is not None:
        lines.append(f"- P10-P90 interval hit rate on the last backtest fold: "
                     f"{s['interval_coverage_last_fold']:.1%} (target 80%)")
    lines += ["", "## Backtest leaderboard", "", md_table(result["leaderboard"]),
              "", "## Accuracy by site (selected model)", "", md_table(result["by_site"]),
              "", "## Accuracy by horizon", "", md_table(decay)]
    versus = series_vs_baseline(preds, best)
    if versus is not None:
        losing = versus[versus["gain"] < 0]
        lines += ["", "## Series vs the moving-average baseline", "",
                  f"{len(versus) - len(losing)} of {len(versus)} series beat the baseline. "
                  "The five weakest:", "", md_table(versus.head(5))]
    imp = feature_importance(result["model"])
    if imp is not None:
        lines += ["", "## Top features", "", md_table(imp)]
    lines += ["", "## Daily forecast shape by site", ""]
    lines += [f"- {site}: `{spark}`" for site, spark in trend.items()]
    lines += ["", "## Weekly totals with P10-P90 range", "", md_table(weekly, "{:,.0f}"), ""]
    return "\n".join(lines)
