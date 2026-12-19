# Customer Churn Analysis & Retention Insights

A churn analysis of a subscription business, from raw tables to a retention
plan. SQL models the monthly KPIs, churn hazard by segment and cohort activity;
Python adds cohort retention, RFM lifecycle segments, churn drivers with
confidence intervals, an out-of-time validated risk score and a prioritised
call list. Everything lands in one self-contained HTML report (inline CSS and
SVG, no JavaScript, no external assets).

**My role:** Data Analyst

## What it does

1. **Data**: 4,000 simulated subscribers over 24 months in SQLite
   (`customers`, `activity_monthly`, `cancellations`), with known churn drivers
   so the analysis can be checked against the truth.
2. **SQL layer** (`sql/queries/`): monthly actives, sign-ups, cancellations,
   churn rate and ARPU; churn per active customer-month by channel, plan,
   region and sign-up offer; cancellation reasons by plan; cohort activity.
3. **Cohorts**: retention matrix by sign-up month and pooled retention curves
   by channel, plan and sign-up offer, counting a cohort at age *k* only once it
   has reached it.
4. **Drivers**: next-quarter churn by attribute band with Wilson intervals and
   lift, plus a logistic regression read as odds ratios.
5. **Segments**: RFM scores and lifecycle segments (New, Champions, Loyal,
   Needs attention, At risk, Hibernating) with their churn and lost revenue.
6. **Risk score**: logistic regression and XGBoost trained on five monthly
   snapshots and validated on a later month whose label window does not overlap.
7. **Retention plan**: today's customers scored, a next-best action per
   customer from ordered rules, segments ranked by revenue at risk, and a CSV
   call list.

Definitions and design choices: [`docs/methodology.md`](docs/methodology.md).

## Run it

Python 3.9+ with numpy, pandas, scikit-learn and xgboost (pytest for tests).

```bash
python -m churnlens all --out out          # build churn.db, write the report and CSVs (~8 s)
python -m churnlens build --db churn.db    # just the database
python -m churnlens sql churn_by_segment   # run one SQL query against churn.db
python -m churnlens report --out out       # report from an existing database
python -m pytest -q
```

Outputs in `out/`: `retention_report.html`, `retention_targets.csv` (top 200
customers by revenue at risk, with their action), `segment_priorities.csv`.

## Layout

```
sql/schema.sql              warehouse tables
sql/queries/*.sql           monthly KPIs, churn hazard by segment, cancel reasons, cohort activity
churnlens/simulate.py       synthetic customers, monthly behaviour and cancellations
churnlens/db.py             SQLite load and query runner
churnlens/cohorts.py        retention matrix and curves
churnlens/features.py       per-customer snapshot and 3-month churn label
churnlens/segments.py       RFM scores and lifecycle segments
churnlens/drivers.py        banded churn rates, Wilson intervals, odds ratios
churnlens/risk.py           risk models, out-of-time validation, calibration
churnlens/recommend.py      next-best action, segment priorities, call list
churnlens/insights.py       findings sentences filled from the numbers
churnlens/svg.py            inline SVG charts
churnlens/report.py         HTML report
tests/                      pytest suite (21 tests)
```

## Results on the synthetic data

Default build (seed 11), measured with `python -m churnlens all`:

- Monthly churn averaged **6.3%** over the 12 complete months to 2024-11.
- Paid social sign-ups churn at 24.2% per quarter against 12.8% for referrals.
  After 12 months 60% of referral sign-ups are still customers, 33% of paid
  social ones.
- Discount sign-ups: 25.1% quarterly churn against 16.3% at full price; 12-month
  retention 33% against 50%.
- Customers averaging 0-1 sessions a month churn at 27.9% a quarter, 10+ at
  12.5%. Two or more tickets in a quarter: 23.0%.
- Region, which has no effect in the simulator, comes out flat (17.7% to
  19.8%), as it should.
- Price is the most common stated reason (34% of 1,844 cancellations; 43% on
  the basic plan).

| Risk model (validated on 2024-08) | ROC AUC | PR AUC | Top-10% lift | Top-10% capture |
|---|---|---|---|---|
| Logistic regression | **0.622** | **0.303** | 1.76x | 18% |
| XGBoost | 0.610 | 0.288 | 1.64x | 16% |

Base rate 20.7%. The score is modest: in the simulator, churn depends mostly
on the month it happens in (that month's sessions and tickets), which a
snapshot taken up to three months earlier only partly sees. Adding
recent-ticket and zero-session features did not move it, so they were left
out. By quintile it predicts 6% to 29% against actual 13% to 31%, so it ranks
well but under-states risk at the low end, and its top decile finds churners at
1.8x the rate of a random call list.

Retention plan for the 2,156 customers active in 2024-12: **$12,893** of
monthly revenue at risk. Champions carry the most ($3.3k) because they are
worth more, not because they are likelier to leave; New and Needs attention
follow at about $2.8-2.9k each.

All numbers come from synthetic data and describe the simulator, not a real
business.

## Next steps

- Survival model (Cox or discrete-time hazard) to estimate time to churn
- Uplift test design: hold out part of the call list to measure what the
  actions actually save
- Monthly scheduled refresh writing the call list to the CRM
