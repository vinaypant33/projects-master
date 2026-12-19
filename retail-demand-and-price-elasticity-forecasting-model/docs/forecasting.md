# Demand forecasting

## Setup

Each day is forecast 7 days ahead for every store and product. The forecast
can use the planned price and display flag for that day (a retailer knows its
own promotion calendar), the calendar, and sales at least 7 days old.

Features (`elastic/features.py`): day-of-week dummies, two yearly Fourier
harmonics, holiday and pre-holiday flags, log price, price relative to the
recent regular price (the highest non-promotion price in the last 56 days),
discount depth, display, and lags of `log1p(units)` at 7, 14 and 28 days plus
7- and 28-day rolling means of the 7-day lag.

## Models

| Model | What it is |
|---|---|
| seasonal_naive | units on the same weekday last week |
| ridge | ridge regression on `log1p(units)` with store and product dummies |
| gbm | `HistGradientBoostingRegressor`, Poisson loss, native categorical store/product/category |

The ridge model first under-forecast by about 4%: `exp` of a mean log is
below the mean. A smearing factor (the mean of `exp(residual)` on the training
data) brought the bias to +1%.

## Backtest

Rolling origin over the last three 28-day blocks; for each block the models
are refitted on all earlier data. Metrics are WAPE (sum of absolute errors /
sum of units) and bias (sum of errors / sum of units), overall and split into
promotion and regular days. The Poisson noise alone puts a floor of roughly
0.2 on WAPE at these sales levels (about 15 units per store-day).

## Forecasters are not pricing models

`python -m elastic whatif` moves the planned price by a few percent and
measures how much each forecaster's prediction changes. Both learned models
forecast well, but their implied elasticities are far from the truth (MAE 0.46
for ridge, which shares one price slope across products, and 0.52 for the GBM,
which overstates price sensitivity), against 0.06 for the controlled Poisson
regression. Lag features and seasonality carry most of their accuracy. Use the
elasticity model for price decisions and the forecaster for volume planning
at the chosen price.
