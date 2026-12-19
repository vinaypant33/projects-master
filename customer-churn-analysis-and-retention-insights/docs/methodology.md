# Methodology

## Definitions

- **Active in a month**: the customer has an `activity_monthly` row for it,
  i.e. paid for that month. A customer is active in the month they cancel.
- **Churn**: a row in `cancellations`. Monthly churn rate = cancellations dated
  in the month / customers active that month.
- **Open month**: the newest month in the data has activity but its
  cancellations are not in yet, so it is left out of churn rates and label
  windows.
- **Cohort**: sign-up month. Month of life 0 is the sign-up month. Retention at
  age *k* = share of the cohort with activity *k* months after signing up.
  Cells a cohort has not reached are blank, not zero.

## Comparing segments fairly

Lifetime churn share punishes older segments for having been around longer.
`sql/queries/churn_by_segment.sql` uses a hazard instead: cancellations per
active customer-month. The pooled retention curves only count a cohort at age
*k* if it has reached age *k*.

## Snapshots and labels

`features.snapshot(conn, cutoff, horizon=3)` takes every customer active at the
end of the cutoff month and builds features from activity up to and including
it: tenure, sessions this month and over the last three, trend against the
prior three, add-on orders and revenue, months since the last order, support
tickets, discount use, plan, channel and region. The label is a cancellation
in the following three months.

## Drivers

Eight consecutive monthly snapshots are pooled for the driver tables, so one
customer can appear several times. The Wilson intervals therefore look tighter
than they are; the tables rank drivers rather than test them. The logistic
regression gives each driver's effect with the others held fixed, as an odds
ratio per standard deviation (numeric) or against the first level
(categorical).

## Risk score

Trained on five monthly snapshots, validated on a later snapshot whose label
window starts after every training label window has ended
(`risk.check_no_overlap` enforces it). Logistic regression and a shallow
XGBoost model are compared on PR AUC, because the business use is ranking a
call list, and on the share of churners caught in the top 10%.

## Retention plan

Customers active in the newest month are scored. Revenue at risk is risk x
average monthly revenue over the last three months. Each customer gets one
next-best action from ordered rules (open support issues first, then
disengagement, onboarding, plan fit, high value, default email), and segments
are ranked by total revenue at risk.

## Synthetic data

`churnlens/simulate.py` builds the customers. Engagement is a random walk per
customer, and the monthly cancellation chance depends on this month's sessions,
recent support tickets, the first three months of tenure, plan, channel and a
sign-up discount. Region has no effect in the simulator, which is a useful
check: any region difference the analysis reports is noise.
