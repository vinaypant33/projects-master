# Design notes

## Problem framing

Operations plan stock and labour a few weeks ahead, per site and SKU. The
pipeline therefore forecasts **daily units per (site, SKU) for the next 28
days**, gives a P10-P90 range alongside the point forecast, and writes
everything to a run folder that a planning sheet or BI tool can read.

## One-step models, forecast recursively

Every model predicts tomorrow from features that only look backwards (lags
1/7/14/28, 7- and 28-day rolling mean and spread, the mean of the last four
same weekdays) plus drivers that are known ahead of time (calendar, holiday
flag, planned promotion and its price). To forecast 28 days, each day's
prediction is written back and the next day's features are rebuilt from it.

The alternative, one direct model per horizon, avoids compounding errors but
needs 28 models or a horizon feature and features restricted to lags >= the
horizon. With the recursive design one model serves every horizon, and the
backtest measures the compounding honestly because it runs the same loop.

Leakage guard: rolling windows are computed on the series shifted by one day,
and `tests/test_data_features.py` checks that `roll_mean_7` on day *t* equals
the mean of days *t-7 .. t-1*.

## Backtest and model selection

Rolling origin, three folds of 28 days at the end of the history. For each
fold the models are refitted on everything before the origin and forecast the
whole window recursively. The model with the lowest pooled WAPE wins; the
worst-fold WAPE is reported next to it so a model that wins on average but is
unstable is visible.

WAPE rather than MAPE: low-volume days make MAPE explode, and WAPE reads as
"share of volume mis-forecast", which is what a planner cares about. Bias is
reported separately because a model can have a fine WAPE and still
systematically under-forecast.

## Intervals

Quantiles of `actual / forecast` from the selected model's backtest, per
horizon bucket (1-7, 8-14, 15+ days), applied as multipliers. They are checked
by calibrating on all folds but the last and measuring the hit rate on the
last one, which is printed in the run report.

## Outputs

`runs/<UTC timestamp>/` holds `forecast.csv`, `leaderboard.csv`,
`by_site.csv`, `intervals.csv`, `backtest.csv`, `report.md`, `model.pkl` and a
`manifest.json` with the config, data date range, a fingerprint of the input
data, the package and Python versions, and the selected model. `predict`
reuses a saved run so the daily job does not need to re-run the backtest.

`model.pkl` is a pickle: only load run folders the pipeline wrote itself.

## Synthetic data

`dfp/data.py` builds 3 sites x 8 SKUs x 730 days from level, trend, weekly
shape, yearly season, promotions with a 10-25% price cut and holidays, drawn
from a negative binomial (dispersion 12). That noise sets a floor on what any
model can reach, which is why the best WAPE sits in the mid-20s rather than
near zero.
