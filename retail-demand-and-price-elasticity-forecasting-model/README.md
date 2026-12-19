# Retail Demand & Price Elasticity Forecasting Model

Estimates how sensitive each product's demand is to price, forecasts daily
demand per store and product, and turns the elasticities into price
sensitivity curves and guardrailed price recommendations. Everything runs on a
simulated retail chain whose true elasticities are known, so each estimate can
be checked.

**My role:** Data Scientist

## What it does

1. **Simulates** two years of daily sales (16 products x 4 stores) from a
   constant-elasticity demand model with seasonality, holidays, displays and
   promotions that are timed for busy weeks, as real ones are.
2. **Estimates elasticity** per product with a Poisson regression on
   `log(price)` that controls for store, day of week, season, holidays, display
   and trend, with standard errors. A naive price-only fit is kept to show the
   bias it suffers ([docs/elasticity.md](docs/elasticity.md)).
3. **Forecasts demand** 7 days ahead with engineered calendar, price and lag
   features: seasonal naive, ridge (log scale, smearing-corrected) and Poisson
   gradient boosting, in a rolling-origin backtest
   ([docs/forecasting.md](docs/forecasting.md)).
4. **Prices**: demand, revenue and profit curves with a 95% band, and the
   profit-maximizing price within +/-20% of the current price, as charts.
5. **What-if**: forecast the last four weeks at a different price, and compare
   the price response the forecasters learned with the true one.

## Run it

Python 3.9+ with numpy, pandas and scikit-learn; matplotlib for the charts.

```bash
python -m elastic simulate            # out/sales.csv, out/products.csv
python -m elastic elasticity --naive  # estimates vs truth, with and without controls
python -m elastic backtest            # WAPE / bias of the three forecasters
python -m elastic price               # recommendations + out/curves/<product>.png
python -m elastic whatif --pct -0.10  # forecast at 10% lower prices
python -m elastic report --write      # everything -> docs/results.md (about 30 s)
python -m pytest -q
```

## Layout

```
elastic/simulate.py     sales simulator with known elasticities
elastic/features.py     calendar, price and lag features
elastic/elasticity.py   Poisson elasticity model, standard errors, check vs truth
elastic/forecast.py     seasonal naive, ridge, gradient boosting
elastic/backtest.py     rolling-origin backtest, WAPE and bias
elastic/curves.py       demand / revenue / profit curves, optimal price
elastic/plots.py        sensitivity charts
elastic/whatif.py       repricing scenarios, implied elasticity
elastic/report.py       markdown results report
tests/                  pytest suite (15 tests)
docs/                   method notes and results
```

## Results on the simulated data

From [`docs/results.md`](docs/results.md) (seed 7, 46,720 rows):

| Elasticity model | MAE vs truth | Mean error | 95% CI covers truth |
|---|---|---|---|
| Naive (price only) | 0.785 | -0.785 | 0 of 16 |
| Poisson with controls | 0.058 | +0.031 | 16 of 16 |

| Forecaster (7 days ahead, 3 folds) | WAPE | Bias |
|---|---|---|
| Seasonal naive | 0.443 | -0.7% |
| Ridge | 0.235 | +1.0% |
| Gradient boosting (Poisson) | 0.227 | +3.3% |

- Promotions timed for busy weeks make the naive estimate far too elastic for
  every product; controlling for season, holidays and displays removes it.
- Both learned forecasters halve the seasonal-naive error, close to the
  Poisson noise floor of about 0.2. Their implied price response, however, is
  poor (MAE 0.46 and 0.52 vs 0.06 for the elasticity model), so prices come
  from the elasticity model, not from the forecaster.
- 12 of 16 price recommendations hit the +/-20% guardrail: on this data the
  optimum lies outside the price range that was actually tested.

## Next steps

- Cross-price effects (substitutes within a category) and promotion fatigue
- Hierarchical pooling of elasticities across products in a category
- Price tests to confirm recommendations at the guardrail
- Run on real point-of-sale data, where unobserved confounders will matter
