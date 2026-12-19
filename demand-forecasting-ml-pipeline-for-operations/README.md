# Demand Forecasting ML Pipeline for Operations

A config-driven pipeline that forecasts daily demand per site and SKU for the
next four weeks. It engineers calendar, promotion and lagged-history features,
compares baselines against Ridge, Random Forest and XGBoost in a rolling-origin
backtest, refits the winner on all history, and writes a forecast with P10-P90
ranges, a markdown report and a run manifest to a timestamped folder.

**My role:** Machine Learning Engineer

## What it does

1. **Data**: a synthetic history of 3 sites x 8 SKUs x 730 days with trend,
   weekly and yearly seasonality, planned promotions with price cuts, holidays
   and over-dispersed noise (`dfp/data.py`). Any CSV with the same columns
   (`date, site, sku, units, price, promo, holiday`) works in its place.
2. **Features**: lags 1/7/14/28, rolling 7/28-day mean and spread, the mean of
   the last four same weekdays, calendar terms, holiday flag, promotion flag and
   price relative to the regular price. Every history feature is computed from
   the series shifted by one day, and a test checks it.
3. **Backtest**: three 28-day folds at the end of the history. Each model is
   refitted before every fold and forecasts the whole window recursively, the
   same way it is used in production.
4. **Selection and forecast**: lowest pooled WAPE wins, is refitted on the full
   history and forecasts the next 28 days. A promotion plan CSV can be passed
   in to set future prices.
5. **Intervals**: P10/P90 multipliers from the winner's backtest errors per
   horizon bucket, checked on a held-out fold.
6. **Outputs**: `runs/<timestamp>/` with `forecast.csv`, `leaderboard.csv`,
   `by_site.csv`, `intervals.csv`, `backtest.csv`, `report.md`, `model.pkl` and
   `manifest.json`. `predict` reuses a saved run for daily refreshes without
   re-running the backtest.

Design decisions are written up in [`docs/design.md`](docs/design.md).

## Run it

Python 3.9+ with numpy, pandas, scikit-learn and xgboost (pytest for tests).

```bash
python -m dfp run                                   # full pipeline with config/pipeline.json
python -m dfp run --promo-plan examples/promo_plan.csv
python -m dfp backtest --models moving_average xgboost --horizon 14
python -m dfp generate --out history.csv            # write the synthetic history
python -m dfp run --history history.csv --out runs  # same pipeline on a CSV
python -m dfp predict runs/<timestamp> --history history.csv --out forecast.csv
python -m pytest -q
```

The full default run (5 models x 3 folds plus the final fit) takes about 30
seconds on a laptop.

## Layout

```
config/pipeline.json   data source, horizon, folds, candidate models and their parameters
dfp/data.py            synthetic multi-site demand generator
dfp/features.py        calendar, driver and lagged history features
dfp/models.py          model registry: seasonal naive, moving average, ridge, random forest, xgboost
dfp/forecast.py        recursive multi-step forecasting
dfp/backtest.py        rolling-origin backtest and leaderboard
dfp/intervals.py       empirical P10/P90 intervals by horizon bucket
dfp/metrics.py         WAPE, MAE, RMSE, bias
dfp/io.py              history loading and the future calendar / promo plan
dfp/pipeline.py        run() and predict()
dfp/outputs.py         run folders, manifest, saved model bundle
dfp/report.py          markdown run report
dfp/__main__.py        command line
examples/              sample promotion plan
tests/                 pytest suite (24 tests)
```

## Results on the synthetic data

Default config, seed 42, 24 series, three 28-day backtest folds (2,016
forecast rows per model):

| Model | WAPE | Bias | Worst-fold WAPE |
|---|---|---|---|
| Random forest | **0.266** | -0.3% | 0.277 |
| XGBoost | 0.266 | -0.7% | 0.282 |
| Ridge | 0.277 | +3.3% | 0.292 |
| 28-day moving average | 0.297 | -2.2% | 0.315 |
| Seasonal naive (last week) | 0.394 | -3.2% | 0.407 |

- The selected random forest cuts WAPE by about 10% relative to the moving
  average and by a third relative to seasonal naive. It beat the moving
  average on 16 of the 24 series; the report lists the ones where it did not.
- The data's noise sets a floor: simulating the same negative binomial noise
  around the true mean gives a WAPE of about 0.24, so the models are within a
  few points of what is reachable.
- The P10-P90 interval, calibrated on the first two folds, contained 80.7% of
  actuals on the third (target 80%).
- The 28-day rolling mean carries most of the random forest's importance
  (0.64), followed by price ratio (0.08), which is how the model picks up
  promotions.

These numbers describe synthetic data built to behave like order counts; they
are not a claim about any real business.

## Next steps

- Hierarchical reconciliation so SKU forecasts add up to site totals
- Direct multi-horizon models to compare against the recursive loop
- A promotion-uplift model trained on deeper discounts than the history holds
- Schedule `predict` daily and `run` monthly, with drift alerts when the live
  WAPE moves away from the backtest
