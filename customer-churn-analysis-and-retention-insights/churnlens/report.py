"""Render the analysis as one self-contained HTML page (inline CSS and SVG)."""
from __future__ import annotations

from datetime import date
from html import escape

import pandas as pd

from . import svg
from .insights import findings

CSS = """
:root { --ink:#2b2118; --muted:#8a7b6b; --paper:#faf6ef; --rule:#e6dccd; --accent:#c4572e; --teal:#2f6f73; }
* { box-sizing: border-box; }
body { margin:0; background:var(--paper); color:var(--ink); font:17px/1.6 Georgia, 'Times New Roman', serif; }
main { max-width: 760px; margin: 0 auto; padding: 56px 24px 96px; }
.kicker { text-transform: uppercase; letter-spacing: .14em; font: 600 12px/1 system-ui, sans-serif; color: var(--accent); }
h1 { font-size: 42px; line-height: 1.12; margin: 12px 0 10px; font-weight: 400; }
.dek { color: var(--muted); font-style: italic; margin: 0 0 28px; }
h2 { font-weight: 400; font-size: 26px; margin: 56px 0 6px; border-top: 1px solid var(--ink); padding-top: 14px; }
h2 span { color: var(--accent); font-size: 15px; margin-right: 10px; font-family: system-ui, sans-serif; }
.sub { color: var(--muted); margin: 0 0 18px; font-size: 15px; }
ol.findings { padding-left: 22px; } ol.findings li { margin: 0 0 10px; }
.stats { display: grid; grid-template-columns: repeat(4, 1fr); border-top: 3px double var(--ink); border-bottom: 1px solid var(--rule); margin: 24px 0; }
.stats div { padding: 14px 8px; } .stats b { display:block; font-size: 30px; font-weight: 400; }
.stats small { color: var(--muted); font: 12px system-ui, sans-serif; text-transform: uppercase; letter-spacing: .06em; }
table { border-collapse: collapse; width: 100%; font: 13px/1.4 system-ui, sans-serif; margin: 10px 0 6px; }
th { text-align: left; font-weight: 600; border-bottom: 1px solid var(--ink); padding: 6px 8px; }
td { border-bottom: 1px solid var(--rule); padding: 6px 8px; } td.n, th.n { text-align: right; font-variant-numeric: tabular-nums; }
figure { margin: 18px 0 8px; } figcaption { color: var(--muted); font-size: 13px; font-style: italic; }
.note { font-size: 13px; color: var(--muted); border-left: 3px solid var(--accent); padding-left: 12px; }
footer { margin-top: 64px; font-size: 13px; color: var(--muted); border-top: 1px solid var(--rule); padding-top: 12px; }
"""


def table(df: pd.DataFrame, formats: dict | None = None, labels: dict | None = None) -> str:
    formats, labels = formats or {}, labels or {}
    numeric = {c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])}
    head = "".join(f'<th class="{"n" if c in numeric else ""}">{escape(labels.get(c, str(c).replace("_", " ")))}</th>'
                   for c in df.columns)
    body = []
    for rec in df.itertuples(index=False):
        cells = []
        for c, v in zip(df.columns, rec):
            text = formats[c].format(v) if c in formats else str(v)
            cells.append(f'<td class="{"n" if c in numeric else ""}">{escape(text)}</td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def section(num: int, title: str, sub: str, body: str) -> str:
    return f'<h2><span>{num:02d}</span>{escape(title)}</h2><p class="sub">{escape(sub)}</p>{body}'


def figure(svg_markup: str, caption: str) -> str:
    return f"<figure>{svg_markup}<figcaption>{escape(caption)}</figcaption></figure>"


def render(r: dict) -> str:
    k = r["kpis_complete"].tail(12)
    lb = r["risk"]["leaderboard"]
    best = r["risk"]["best"]
    stats = [
        (f"{r['kpis']['active'].iloc[-1]:,}", "active customers"),
        (f"{k['churn_rate'].mean():.1%}", "avg monthly churn"),
        (f"${k['arpu'].mean():.0f}", "avg revenue / customer"),
        (f"${r['priorities']['revenue_at_risk'].sum():,.0f}", "monthly revenue at risk"),
    ]
    stat_html = '<div class="stats">' + "".join(f"<div><b>{escape(v)}</b><small>{escape(t)}</small></div>"
                                               for v, t in stats) + "</div>"

    parts = [
        '<p class="kicker">Retention review</p>',
        "<h1>Who leaves, when, and what to do about it</h1>",
        f'<p class="dek">{r["customers"]:,} subscription customers, activity to {r["last_month"]}. '
        f"Prepared {date.today():%d %B %Y}.</p>",
        stat_html,
        "<ol class=\"findings\">" + "".join(f"<li>{escape(f)}</li>" for f in findings(r)) + "</ol>",
    ]

    km = r["kpis_complete"]
    parts.append(section(1, "The churn picture", "Cancellations as a share of customers active that month.",
                         figure(svg.column_chart(list(km["month"]), list(km["churn_rate"]), title="Monthly churn"),
                                f"Monthly churn rate, {km['month'].iloc[0]} to {km['month'].iloc[-1]}. "
                                f"{r['last_month']} is excluded because it is still open.")))

    totals = r["reasons"].groupby("reason")["cancellations"].sum().sort_values(ascending=False)
    reasons = r["reasons"].pivot(index="reason", columns="plan", values="share").fillna(0).loc[totals.index]
    reason_bars = svg.bar_chart([s.replace("_", " ") for s in totals.index],
                                list(totals / totals.sum()), title="Cancellation reasons",
                                color=svg.PALETTE[3])
    parts.append(section(2, "Why they say they leave",
                         "Reason given at cancellation, all plans, and its share within each plan.",
                         figure(reason_bars, f"Share of {int(totals.sum()):,} cancellations by stated reason.")
                         + table(reasons.reset_index(), {c: "{:.0%}" for c in reasons.columns})))

    m = r["retention_matrix"]
    ages = [c for c in m.columns if c != "size"]
    heat = svg.heatmap(list(m.index), ages, m[ages].values.tolist(), title="Cohort retention")
    ch = r["curves"]["channel"]
    offer = r["curves"]["signup_offer"]
    parts.append(section(3, "Cohorts", "Share of each sign-up month still subscribed N months later.",
                         figure(heat, "Rows are sign-up months, columns months since sign-up (%).")
                         + figure(svg.line_chart({c: list(ch[c]) for c in ch.columns}, list(ch.index),
                                                 y_max=1.0, title="Retention by channel"),
                                  "Pooled retention by acquisition channel.")
                         + figure(svg.line_chart({c: list(offer[c]) for c in offer.columns}, list(offer.index),
                                                 y_max=1.0, title="Retention by sign-up offer"),
                                  "Discount sign-ups against full price.")))

    d = r["drivers"]
    plan_rows = d[d["attribute"] == "plan"]  # every attribute partitions the same customers
    base = plan_rows["churned"].sum() / plan_rows["customers"].sum()
    show = d[d["attribute"].isin(["channel", "plan", "signup_offer", "sessions_avg_3", "tickets_3"])]
    labels = [f"{a.replace('_avg_3', '').replace('_3', '')}: {v}" for a, v in zip(show["attribute"], show["value"])]
    bars = svg.bar_chart(labels, list(show["churn_rate"]), list(show["ci_low"]), list(show["ci_high"]),
                         reference=base, title="Churn by attribute")
    odds = r["odds"].head(8)[["feature", "odds_ratio"]]
    parts.append(section(4, "What drives churn", f"Next-quarter churn across {r['pooled_rows']:,} customer "
                         "snapshots, with 95% Wilson intervals.",
                         figure(bars, "Quarterly churn rate by attribute; the dashed line is the overall rate.")
                         + "<p>Holding the other factors fixed (logistic regression, odds per standard "
                           "deviation or against the baseline level):</p>"
                         + table(odds, {"odds_ratio": "{:.2f}"})))

    seg = r["segments"]
    parts.append(section(5, "Segments", f"RFM lifecycle segments at {r['cutoffs']['valid']} and what "
                         "happened over the next quarter.",
                         table(seg, {"share": "{:.0%}", "churn_rate": "{:.1%}", "monthly_revenue": "${:.0f}",
                                     "avg_sessions": "{:.1f}", "avg_tickets_3": "{:.2f}",
                                     "monthly_revenue_lost": "${:,.0f}"})))

    board = lb.reset_index().rename(columns={"index": "model"})[
        ["model", "roc_auc", "pr_auc", "top10_lift", "top10_capture", "brier"]]
    cal = r["calibration"].assign(bin=lambda c: c["bin"] + 1)
    parts.append(section(6, "Churn risk score", f"Trained on {', '.join(r['cutoffs']['train'])}; "
                         f"validated on {r['cutoffs']['valid']} (labels from the following quarter).",
                         table(board, {"roc_auc": "{:.3f}", "pr_auc": "{:.3f}", "top10_lift": "{:.2f}x",
                                       "top10_capture": "{:.0%}", "brier": "{:.3f}"})
                         + f"<p>Calibration of the {escape(best)} score, by quintile of predicted risk:</p>"
                         + table(cal, {"predicted": "{:.1%}", "actual": "{:.1%}"},
                                 {"bin": "quintile"})))

    pr = r["priorities"][["segment", "customers", "avg_risk", "expected_churners", "revenue_at_risk", "play_detail"]]
    tg = r["targets"].head(15)
    parts.append(section(7, "Retention plan", f"Customers active in {r['cutoffs']['score']}, scored for the "
                         "next quarter. Revenue at risk = risk x monthly revenue.",
                         table(pr, {"avg_risk": "{:.1%}", "expected_churners": "{:.0f}",
                                    "revenue_at_risk": "${:,.0f}"}, {"play_detail": "play"})
                         + f"<p>Action mix for the top {len(r['targets'])} customers by revenue at risk:</p>"
                         + table(r["actions"], {"revenue_at_risk": "${:,.0f}"})
                         + "<p>The first fifteen of them:</p>"
                         + table(tg, {"risk": "{:.1%}", "monthly_revenue": "${:.0f}", "revenue_at_risk": "${:.2f}"})))

    parts.append('<p class="note">Synthetic data generated by <code>churnlens/simulate.py</code>. Churn '
                 "rates by attribute pool eight monthly snapshots, so a customer can appear more than once; "
                 "use them to rank drivers, not as independent samples.</p>")
    parts.append("<footer>churnlens · cohort retention, drivers, risk scoring and a retention plan</footer>")

    return ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<title>Retention review</title><style>{CSS}</style></head><body><main>"
            + "".join(parts) + "</main></body></html>")
