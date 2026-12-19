"""Price sensitivity curves and the profit-maximizing price.

With a constant elasticity beta, demand at price p relative to the current
price p0 is q(p) = q0 * (p / p0) ** beta. Revenue is p * q and profit is
(p - unit_cost) * q.

If beta < -1 the profit-maximizing price has a closed form,
p* = unit_cost * beta / (1 + beta). If demand is inelastic (beta >= -1) profit
keeps rising with price in this model, which is not believable far from the
prices actually observed, so recommendations are always limited to a band
around the current price (default +/-20%).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def demand_curve(q0: float, p0: float, beta: float, prices: np.ndarray) -> np.ndarray:
    return q0 * (np.asarray(prices, float) / p0) ** beta


def curve_table(q0: float, p0: float, unit_cost: float, beta: float, se: float = 0.0,
                band: float = 0.3, n: int = 61) -> pd.DataFrame:
    """Demand, revenue and profit over prices p0*(1-band) .. p0*(1+band), with a 95% band."""
    prices = np.linspace(p0 * (1 - band), p0 * (1 + band), n)
    out = pd.DataFrame({"price": prices})
    for tag, b in (("", beta), ("_low", beta - 1.96 * se), ("_high", beta + 1.96 * se)):
        q = demand_curve(q0, p0, b, prices)
        out[f"units{tag}"] = q
        out[f"revenue{tag}"] = prices * q
        out[f"profit{tag}"] = (prices - unit_cost) * q
    return out


def optimal_price(p0: float, unit_cost: float, beta: float, guardrail: float = 0.2) -> dict:
    """Profit-maximizing price within p0 * (1 +/- guardrail)."""
    lo, hi = p0 * (1 - guardrail), p0 * (1 + guardrail)
    if beta < -1:
        unconstrained = unit_cost * beta / (1 + beta)
        price = float(np.clip(unconstrained, lo, hi))
    else:
        unconstrained = float("inf")
        price = hi
    return {"price": price, "unconstrained": unconstrained, "at_guardrail": price in (lo, hi)}


def recommendations(products: pd.DataFrame, estimates: pd.DataFrame, sales: pd.DataFrame,
                    guardrail: float = 0.2, recent_days: int = 28) -> pd.DataFrame:
    """Per product: current regular price, recent demand, estimated elasticity and the
    profit-optimal price with its expected change in units and profit."""
    recent = sales[sales["date"] > sales["date"].max() - pd.Timedelta(days=recent_days)]
    regular = recent[~recent["display"].astype(bool)]
    rows = []
    for prod in products.merge(estimates, on="product").itertuples():
        g = regular[regular["product"] == prod.product]
        p0 = float(g["price"].median())
        q0 = float(g["units"].mean())
        opt = optimal_price(p0, prod.unit_cost, prod.elasticity, guardrail)
        q1 = float(demand_curve(q0, p0, prod.elasticity, opt["price"]))
        profit0, profit1 = (p0 - prod.unit_cost) * q0, (opt["price"] - prod.unit_cost) * q1
        rows.append({"product": prod.product, "category": prod.category, "unit_cost": prod.unit_cost,
                     "price": p0, "units_per_store_day": q0, "elasticity": prod.elasticity,
                     "optimal_price": opt["price"], "at_guardrail": opt["at_guardrail"],
                     "units_change": q1 / q0 - 1, "profit_change": profit1 / profit0 - 1})
    return pd.DataFrame(rows)
