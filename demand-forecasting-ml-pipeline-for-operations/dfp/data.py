"""Synthetic daily demand for a set of SKUs stocked at several sites.

Each series is built from a base level, a slow trend, a weekly pattern, a
yearly season, planned promotions (with a price cut) and public holidays, then
drawn from a negative binomial so the noise is over-dispersed like real order
counts. Everything comes from one seed, so backtest numbers are reproducible.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SITES = ("north", "south", "west")

# Fixed-date holidays plus a few movable ones per year, close enough for a
# synthetic calendar.
HOLIDAYS = [
    "2023-01-01", "2023-01-26", "2023-03-08", "2023-08-15", "2023-10-24",
    "2023-11-12", "2023-12-25",
    "2024-01-01", "2024-01-26", "2024-03-25", "2024-08-15", "2024-10-12",
    "2024-11-01", "2024-12-25",
    "2025-01-01", "2025-01-26", "2025-03-14", "2025-08-15", "2025-10-02",
    "2025-10-20", "2025-12-25",
]


def holiday_flags(dates: pd.DatetimeIndex) -> np.ndarray:
    return dates.isin(pd.to_datetime(HOLIDAYS)).astype(int)


def _promo_days(rng: np.random.Generator, days: int, rate: float) -> np.ndarray:
    """Promotions start at random and run for 3 to 7 days."""
    promo = np.zeros(days, dtype=int)
    for start in np.flatnonzero(rng.random(days) < rate):
        promo[start:start + rng.integers(3, 8)] = 1
    return promo


def generate(n_skus: int = 8, sites=SITES, start: str = "2023-01-01", days: int = 730,
             seed: int = 42) -> pd.DataFrame:
    """Return one row per (date, site, sku) with units sold and the drivers."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, periods=days, freq="D")
    t = np.arange(days)
    dow = dates.dayofweek.to_numpy()
    holiday = holiday_flags(dates)

    frames = []
    for site in sites:
        site_scale = rng.uniform(0.7, 1.3)
        for k in range(1, n_skus + 1):
            base = rng.uniform(15, 120) * site_scale
            growth = rng.normal(0.0004, 0.0004)
            weekly = 1 + rng.uniform(0.05, 0.35) * np.array([-.3, -.2, -.1, 0, .3, 1, .6])[dow]
            amp, phase = rng.uniform(0.05, 0.35), rng.uniform(0, 2 * np.pi)
            yearly = 1 + amp * np.sin(2 * np.pi * t / 365.25 + phase)
            promo = _promo_days(rng, days, rate=0.012)
            discount = np.where(promo == 1, rng.choice([0.1, 0.15, 0.2, 0.25], size=days), 0.0)
            uplift = 1 + discount * rng.uniform(2.0, 4.0)
            hol = 1 + holiday * rng.uniform(0.3, 0.9)
            mean = base * (1 + growth * t) * weekly * yearly * uplift * hol
            mean = np.clip(mean, 0.5, None)
            # negative binomial with dispersion r: variance = mu + mu^2 / r
            r = 12.0
            units = rng.negative_binomial(r, r / (r + mean))
            list_price = round(rng.uniform(4, 60), 2)
            frames.append(pd.DataFrame({
                "date": dates,
                "site": site,
                "sku": f"SKU-{k:03d}",
                "units": units,
                "price": np.round(list_price * (1 - discount), 2),
                "promo": promo,
                "holiday": holiday,
            }))
    df = pd.concat(frames, ignore_index=True)
    return df.sort_values(["site", "sku", "date"]).reset_index(drop=True)


def series_ids(df: pd.DataFrame) -> list[tuple[str, str]]:
    return list(df[["site", "sku"]].drop_duplicates().itertuples(index=False, name=None))
