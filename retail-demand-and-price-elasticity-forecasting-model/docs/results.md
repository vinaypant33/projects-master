# Results (simulated data, seed 7)

46,720 daily rows: 16 products x 4 stores x 730 days. Regenerate with `python -m elastic report --write`.

## Elasticity estimates vs the true values

| Model | MAE | Mean error | 95% CI covers truth |
|---|---|---|---|
| naive: price only | 0.785 | -0.785 | 0/16 |
| Poisson with controls | 0.058 | +0.031 | 16/16 |

| Product | Category | True | Estimated | SE |
|---|---|---|---|---|
| P001 | beverages | -1.98 | -1.97 | 0.075 |
| P002 | snacks | -1.41 | -1.43 | 0.063 |
| P003 | dairy | -1.00 | -1.07 | 0.107 |
| P004 | household | -1.04 | -1.01 | 0.074 |
| P005 | beverages | -2.56 | -2.59 | 0.084 |
| P006 | snacks | -1.63 | -1.61 | 0.096 |
| P007 | dairy | -0.72 | -0.73 | 0.118 |
| P008 | household | -1.41 | -1.33 | 0.080 |
| P009 | beverages | -2.51 | -2.40 | 0.068 |
| P010 | snacks | -1.66 | -1.62 | 0.094 |
| P011 | dairy | -0.93 | -0.78 | 0.087 |
| P012 | household | -1.49 | -1.48 | 0.104 |
| P013 | beverages | -2.38 | -2.21 | 0.100 |
| P014 | snacks | -2.08 | -2.13 | 0.057 |
| P015 | dairy | -1.06 | -1.10 | 0.094 |
| P016 | household | -1.20 | -1.13 | 0.103 |

## Demand forecast backtest

Three 28-day folds, each day forecast 7 days ahead with the planned price.

| Model | WAPE | Bias | WAPE promo days | WAPE regular days |
|---|---|---|---|---|
| seasonal_naive | 0.443 | -0.007 | 0.421 | 0.451 |
| ridge | 0.235 | +0.010 | 0.202 | 0.252 |
| gbm | 0.227 | +0.033 | 0.192 | 0.246 |

## Price response learned by the forecasters

Finite-difference elasticity of each forecaster on the last 28 days, MAE against the truth:

| Model | MAE |
|---|---|
| Poisson regression with controls | 0.058 |
| ridge (implied) | 0.463 |
| gbm (implied) | 0.523 |

## Price recommendations (+/-20% guardrail)

| Product | Price | Elasticity | Recommended | Units change | Profit change |
|---|---|---|---|---|---|
| P001 | 3.07 | -1.97 | 3.08 | -1% | +0% |
| P002 | 1.66 | -1.43 | 1.99 (guardrail) | -23% | +8% |
| P003 | 1.81 | -1.07 | 2.17 (guardrail) | -18% | +13% |
| P004 | 7.48 | -1.01 | 8.98 (guardrail) | -17% | +19% |
| P005 | 1.16 | -2.59 | 0.93 (guardrail) | +78% | +17% |
| P006 | 3.06 | -1.61 | 3.67 (guardrail) | -26% | +3% |
| P007 | 1.67 | -0.73 | 2.00 (guardrail) | -12% | +17% |
| P008 | 9.10 | -1.33 | 10.92 (guardrail) | -22% | +6% |
| P009 | 2.24 | -2.40 | 2.30 | -6% | +0% |
| P010 | 1.85 | -1.62 | 2.22 (guardrail) | -26% | +5% |
| P011 | 3.85 | -0.78 | 4.62 (guardrail) | -13% | +20% |
| P012 | 6.27 | -1.48 | 7.52 (guardrail) | -24% | +7% |
| P013 | 2.54 | -2.21 | 2.67 | -11% | +0% |
| P014 | 4.07 | -2.13 | 3.52 | +36% | +2% |
| P015 | 3.77 | -1.10 | 4.52 (guardrail) | -18% | +15% |
| P016 | 5.79 | -1.13 | 6.95 (guardrail) | -19% | +16% |
