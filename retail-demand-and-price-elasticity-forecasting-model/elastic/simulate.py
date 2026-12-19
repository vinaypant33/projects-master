"""Synthetic daily retail sales with known price elasticities.

Demand for product i in store s on day t follows a constant-elasticity model

    log E[units] = a_i + b_s + beta_i * log(price / base_price_i)
                   + season_i(t) + dow(t) + holiday(t) + promo_lift * display(t) + trend_i * t

and units are Poisson draws around it. beta_i (the true own-price elasticity)
is stored per product so estimates can be checked.

Prices are not random: like real retailers, the simulated chain runs more
promotions in high-demand weeks (holidays, seasonal peaks). That makes price
and demand correlated through the season, and a naive regression of sales on
price is biased. Estimating elasticity well means controlling for it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

CATEGORIES = {
    # category: (elasticity range, base price range, seasonal amplitude)
    "beverages": ((-2.6, -1.6), (1.0, 3.0), 0.35),
    "snacks": ((-2.2, -1.3), (1.5, 4.0), 0.15),
    "dairy": ((-1.2, -0.5), (1.0, 3.5), 0.05),
    "household": ((-1.6, -0.9), (3.0, 9.0), 0.10),
}
HOLIDAYS = ["12-24", "12-25", "12-31", "01-01", "11-27", "07-04", "05-26", "09-01"]
DOW_EFFECT = np.array([-0.10, -0.12, -0.08, 0.0, 0.12, 0.25, 0.15])  # Mon..Sun


def make_products(n_products: int, rng: np.random.Generator) -> pd.DataFrame:
    cats = list(CATEGORIES)
    rows = []
    for i in range(n_products):
        cat = cats[i % len(cats)]
        (e_lo, e_hi), (p_lo, p_hi), amp = CATEGORIES[cat]
        rows.append({
            "product": f"P{i + 1:03d}", "category": cat,
            "true_elasticity": round(rng.uniform(e_lo, e_hi), 3),
            "base_price": round(rng.uniform(p_lo, p_hi), 2),
            "unit_cost": 0.0,  # filled below
            "base_level": rng.uniform(1.5, 3.2),  # log units per store-day at base price
            "season_amp": amp * rng.uniform(0.7, 1.3),
            "season_peak": rng.uniform(0, 365) if cat != "beverages" else 196.0,  # summer peak
            "trend": rng.normal(0, 0.15) / 365,
        })
    df = pd.DataFrame(rows)
    df["unit_cost"] = (df["base_price"] * rng.uniform(0.45, 0.65, len(df))).round(2)
    return df


def price_path(n_days: int, base: float, seasonal: np.ndarray, holiday: np.ndarray,
               rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Daily shelf price and display flag for one product in one store.

    Base price steps up a little once or twice a year; promotions of 1-2 weeks
    take 10-35% off and come with an in-store display. Promotions are more
    likely to start when seasonal demand is high or a holiday is near.
    """
    price = np.full(n_days, base)
    for step_day in sorted(rng.choice(np.arange(60, n_days - 30), size=2, replace=False)):
        price[step_day:] *= 1 + rng.uniform(0.02, 0.08)
    display = np.zeros(n_days, dtype=bool)
    near_holiday = np.convolve(holiday.astype(float), np.ones(7), mode="same") > 0
    day = 0
    while day < n_days - 7:
        p_start = 0.025 + 0.06 * (seasonal[day] > 0.5 * seasonal.max()) + 0.10 * near_holiday[day]
        if rng.random() < p_start:
            length = int(rng.integers(7, 15))
            price[day:day + length] *= 1 - rng.uniform(0.10, 0.35)
            display[day:day + length] = True
            day += length + int(rng.integers(14, 28))  # cool-down between promotions
        else:
            day += 1
    return np.round(price, 2), display


def simulate(n_products: int = 16, n_stores: int = 4, days: int = 730, seed: int = 7,
             promo_lift: float = 0.25):
    """Return (sales, products): daily rows date/store/product/price/display/units."""
    rng = np.random.default_rng(seed)
    products = make_products(n_products, rng)
    dates = pd.date_range("2024-01-01", periods=days, freq="D")
    doy = dates.dayofyear.to_numpy()
    dow = DOW_EFFECT[dates.dayofweek.to_numpy()]
    holiday = np.isin(dates.strftime("%m-%d"), HOLIDAYS)
    t = np.arange(days)
    store_effect = rng.normal(0, 0.25, n_stores)

    frames = []
    for prod in products.itertuples():
        seasonal = prod.season_amp * np.cos(2 * np.pi * (doy - prod.season_peak) / 365.25)
        for s in range(n_stores):
            price, display = price_path(days, prod.base_price, seasonal, holiday, rng)
            log_mu = (prod.base_level + store_effect[s]
                      + prod.true_elasticity * np.log(price / prod.base_price)
                      + seasonal + dow + 0.6 * holiday + promo_lift * display + prod.trend * t)
            units = rng.poisson(np.exp(log_mu))
            frames.append(pd.DataFrame({
                "date": dates, "store": f"S{s + 1}", "product": prod.product,
                "category": prod.category, "price": price, "display": display,
                "holiday": holiday, "units": units,
            }))
    sales = pd.concat(frames, ignore_index=True)
    return sales, products
