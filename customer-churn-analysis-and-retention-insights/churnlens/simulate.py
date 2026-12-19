"""Synthetic subscription customers with monthly behaviour and cancellations.

The business: a monthly subscription (three plans) with optional add-on
orders. Each customer has a latent engagement level that drifts month to month
as a random walk; the monthly chance of cancelling rises when engagement is
low, after support tickets, in the first months, for the basic plan, and for
customers acquired through paid social or a sign-up discount. Because the
drivers are known, the analysis can be checked against the truth.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

PLANS = {"basic": 9.0, "standard": 19.0, "premium": 39.0}
CHANNELS = {"organic": 0.35, "paid_social": 0.25, "referral": 0.15, "partner": 0.10, "search": 0.15}
REGIONS = {"north": 0.3, "south": 0.25, "east": 0.2, "west": 0.25}

CHANNEL_EFFECT = {"organic": 0.0, "paid_social": 0.45, "referral": -0.45, "partner": 0.1, "search": 0.05}
PLAN_EFFECT = {"basic": 0.35, "standard": 0.0, "premium": -0.3}
REASONS = ["price", "not_using", "service_issue", "switched_competitor", "other"]


@dataclass
class Simulation:
    customers: pd.DataFrame
    activity: pd.DataFrame
    cancellations: pd.DataFrame


def _choice(rng, options: dict, size: int) -> np.ndarray:
    keys = list(options)
    p = np.array(list(options.values()), float)
    return rng.choice(keys, size=size, p=p / p.sum())


def simulate(n_customers: int = 4000, start: str = "2023-01", months: int = 24,
             seed: int = 11) -> Simulation:
    rng = np.random.default_rng(seed)
    periods = pd.period_range(start, periods=months, freq="M")

    # sign-ups grow over time; nobody signs up in the final month
    weights = np.linspace(1.0, 2.2, months - 1)
    signup_idx = rng.choice(months - 1, size=n_customers, p=weights / weights.sum())
    signup_idx.sort()
    ids = np.arange(1, n_customers + 1)
    channel = _choice(rng, CHANNELS, n_customers)
    plan = _choice(rng, {"basic": 0.45, "standard": 0.4, "premium": 0.15}, n_customers)
    region = _choice(rng, REGIONS, n_customers)
    discount_signup = rng.random(n_customers) < np.where(channel == "paid_social", 0.55, 0.2)
    signup_day = rng.integers(1, 29, n_customers)
    signup_date = [periods[m].start_time + pd.Timedelta(days=int(d) - 1)
                   for m, d in zip(signup_idx, signup_day)]

    customers = pd.DataFrame({
        "customer_id": ids,
        "signup_date": pd.to_datetime(signup_date).date,
        "channel": channel,
        "plan": plan,
        "region": region,
        "signup_discount": discount_signup.astype(int),
        "monthly_fee": [PLANS[p] for p in plan],
    })

    log_engagement = rng.normal(1.6, 0.5, n_customers)
    support_propensity = rng.gamma(1.0, 0.12, n_customers)
    basket = rng.uniform(12, 45, n_customers)
    active = np.zeros(n_customers, bool)
    cancelled = np.zeros(n_customers, bool)
    tenure = np.zeros(n_customers, int)
    prev_tickets = np.zeros(n_customers, int)

    base = np.array([CHANNEL_EFFECT[c] + PLAN_EFFECT[p] for c, p in zip(channel, plan)])
    activity_rows, cancel_rows = [], []

    for m, period in enumerate(periods):
        active |= (signup_idx == m) & ~cancelled
        idx = np.flatnonzero(active)
        if idx.size == 0:
            continue
        log_engagement[idx] = np.clip(log_engagement[idx] + rng.normal(-0.03, 0.22, idx.size), -1.0, 3.5)
        eng = np.exp(log_engagement[idx])
        sessions = rng.poisson(eng)
        orders = rng.binomial(sessions, 0.18)
        tickets = rng.poisson(support_propensity[idx] + 0.15 * (sessions == 0))
        used_discount = (rng.random(idx.size) < 0.12 + 0.25 * discount_signup[idx]).astype(int)
        revenue = customers["monthly_fee"].to_numpy()[idx] + orders * basket[idx]

        activity_rows.append(pd.DataFrame({
            "customer_id": ids[idx], "month": str(period), "sessions": sessions, "orders": orders,
            "revenue": np.round(revenue, 2), "support_tickets": tickets, "used_discount": used_discount,
        }))

        logit = (-3.85 + base[idx]
                 + 1.1 * np.maximum(0, 2.0 - np.log1p(sessions))
                 + 0.45 * np.minimum(tickets + prev_tickets[idx], 4)
                 + 0.6 * (tenure[idx] < 3)
                 + 0.35 * discount_signup[idx])
        p_churn = 1 / (1 + np.exp(-logit))
        # nobody cancels in their sign-up month; the last month is still open
        churn = (rng.random(idx.size) < p_churn) & (tenure[idx] > 0) & (m < months - 1)

        for j in np.flatnonzero(churn):
            c = idx[j]
            weights_r = np.array([
                0.6 + 0.8 * (plan[c] == "basic") + 0.6 * discount_signup[c],
                0.4 + 1.5 * (sessions[j] <= 1),
                0.2 + 1.2 * (tickets[j] + prev_tickets[c] > 0),
                0.5,
                0.3,
            ])
            reason = rng.choice(REASONS, p=weights_r / weights_r.sum())
            day = period.start_time + pd.Timedelta(days=int(rng.integers(0, period.days_in_month)))
            cancel_rows.append((int(ids[c]), day.date(), reason))

        prev_tickets[idx] = tickets
        tenure[idx] += 1
        cancelled[idx[churn]] = True
        active[idx[churn]] = False

    activity = pd.concat(activity_rows, ignore_index=True)
    cancellations = pd.DataFrame(cancel_rows, columns=["customer_id", "cancel_date", "reason"])
    return Simulation(customers, activity, cancellations)
