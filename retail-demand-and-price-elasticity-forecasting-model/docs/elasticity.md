# Estimating price elasticity

## The data-generating process

`elastic/simulate.py` draws daily units per store and product from a Poisson
distribution whose log-mean is

    a_product + b_store + beta * log(price / base_price)
    + seasonal cycle + day of week + 0.6 * holiday + 0.25 * display + trend

`beta` is the true own-price elasticity, drawn per product within a range for
its category (beverages and snacks elastic, dairy inelastic). It is saved in
`products.csv` so every estimate can be checked.

Prices move in two ways: one or two small permanent increases a year, and
1-2 week promotions that cut 10-35% and come with an in-store display.
Promotions are deliberately more likely to start in a product's seasonal peak
and in the week around a holiday, because that is what retailers do.

## Why the naive estimate fails

Regressing sales on price alone attributes everything that happens during a
promotion to the price cut: the display lift, the holiday rush and the seasonal
peak. On the default data that makes every product look much more
price-sensitive than it is (mean error -0.79, the 95% interval misses the true
value for all 16 products).

## The controlled model

Per product, a Poisson GLM (scikit-learn `PoissonRegressor`, no penalty) on

- `log(price)`: its coefficient is the elasticity
- store dummies
- display flag
- holiday and the three days before a holiday
- day-of-week dummies
- yearly Fourier terms (two harmonics)
- a linear trend

Poisson regression on the counts avoids the bias of OLS on `log(units)` for
small counts. Standard errors are the square roots of the diagonal of
`(X' diag(mu) X)^-1`; statsmodels is not installed, so they are computed
directly. On the default data the mean absolute error is 0.058 and all 16
intervals contain the true value.

This works because the confounders are observed. With real data, anything
that drives both price and demand and is not in the model (a competitor's
promotion, a stock-out) will still bias the estimate; randomized price tests,
or instruments such as cost changes, are the usual remedies.

## From elasticity to a price

With constant elasticity `beta < -1` the profit-maximizing price is
`unit_cost * beta / (1 + beta)`. For inelastic products (`beta >= -1`) the
model says to keep raising the price, which is not credible far outside the
prices seen in the data, so every recommendation is limited to +/-20% of the
current regular price. Most recommendations end up at that guardrail, which
means the data does not pin down the optimum and a price test is the next step.
