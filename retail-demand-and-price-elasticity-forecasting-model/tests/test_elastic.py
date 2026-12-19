import numpy as np
import pandas as pd
import pytest

from elastic.backtest import backtest, bias, folds, wape
from elastic.elasticity import compare_to_truth, estimate
from elastic.features import add_calendar, add_price, build, lag_columns
from elastic.forecast import GBMDemand, RidgeDemand, SeasonalNaive
from elastic.simulate import simulate


@pytest.fixture(scope="module")
def sim():
    return simulate(n_products=4, n_stores=2, days=400, seed=3)


@pytest.fixture(scope="module")
def feats(sim):
    return build(sim[0])


def test_simulation_shape_and_truth(sim):
    sales, products = sim
    assert len(sales) == 4 * 2 * 400
    assert (sales["units"] >= 0).all() and (sales["price"] > 0).all()
    assert products["true_elasticity"].between(-3, 0).all()
    assert (products["unit_cost"] < products["base_price"]).all()
    # promotions are cheaper than the regular price
    g = sales[sales["product"] == "P001"]
    assert g.loc[g["display"], "price"].mean() < g.loc[~g["display"], "price"].mean()


def test_promotions_cluster_in_busy_periods(sim):
    sales, _ = sim
    hol = sales.groupby("date")["holiday"].first()
    near = np.convolve(hol.to_numpy().astype(float), np.ones(7), mode="same") > 0
    promo_rate = sales.groupby("date")["display"].mean().to_numpy()
    assert promo_rate[near].mean() > promo_rate[~near].mean()


def test_price_features(sim):
    f = add_price(add_calendar(sim[0]))
    assert (f["log_rel_price"] <= 1e-9).all()
    assert f.loc[f["display"] > 0, "discount"].mean() > 0.05
    assert f.loc[f["display"] == 0, "discount"].max() < 1e-9


def test_lags_only_use_past_sales(feats, sim):
    sales = sim[0].sort_values(["store", "product", "date"])
    row = feats.iloc[100]
    past = sales[(sales["store"] == row["store"]) & (sales["product"] == row["product"])
                 & (sales["date"] == row["date"] - pd.Timedelta(days=7))]
    assert np.isclose(row["lag_7"], np.log1p(past["units"].iloc[0]))
    assert not feats[lag_columns()].isna().any().any()


def test_controlled_elasticity_is_close_and_naive_is_biased(sim):
    sales, products = sim
    f = add_calendar(sales)
    good = compare_to_truth(estimate(f, controls=True), products)
    naive = compare_to_truth(estimate(f, controls=False), products)
    assert good["error"].abs().mean() < 0.2
    assert naive["error"].abs().mean() > good["error"].abs().mean()


def test_metrics():
    assert wape([10, 10], [8, 12]) == pytest.approx(0.2)
    assert bias([10, 10], [12, 12]) == pytest.approx(0.2)


def test_folds_are_contiguous_and_end_at_last_day(feats):
    fs = list(folds(feats["date"], n_folds=2, fold_days=14))
    assert fs[-1][1] == feats["date"].max()
    assert fs[1][0] - fs[0][1] == pd.Timedelta(days=1)


@pytest.mark.parametrize("model_cls", [SeasonalNaive, RidgeDemand, GBMDemand])
def test_models_predict_non_negative(feats, model_cls):
    train, test = feats[feats["date"] < "2025-01-15"], feats[feats["date"] >= "2025-01-15"]
    yhat = model_cls().fit(train).predict(test)
    assert len(yhat) == len(test) and (yhat >= 0).all()


def test_learned_models_beat_seasonal_naive(feats):
    metrics, preds = backtest(feats, n_folds=1, fold_days=28)
    by = metrics.set_index("model")["wape"]
    assert by["gbm"] < by["seasonal_naive"] and by["ridge"] < by["seasonal_naive"]
    assert set(preds["model"]) == {"seasonal_naive", "ridge", "gbm"}


def test_optimal_price_closed_form_and_guardrail():
    from elastic.curves import curve_table, optimal_price

    # beta = -2, cost 1 -> p* = 2; current price 1.9 so it is inside the +/-20% band
    opt = optimal_price(1.9, 1.0, -2.0)
    assert opt["price"] == pytest.approx(2.0) and not opt["at_guardrail"]
    t = curve_table(10, 1.9, 1.0, -2.0, band=0.3, n=601)
    assert t.loc[t["profit"].idxmax(), "price"] == pytest.approx(2.0, abs=0.01)
    # inelastic demand: capped at the guardrail
    assert optimal_price(2.0, 1.0, -0.8)["price"] == pytest.approx(2.4)


def test_price_command_writes_charts(tmp_path, sim):
    from elastic.__main__ import main

    sales, products = sim
    sales.to_csv(tmp_path / "sales.csv", index=False)
    products.to_csv(tmp_path / "products.csv", index=False)
    assert main(["price", "--data", str(tmp_path), "--plots", str(tmp_path / "png")]) == 0
    assert len(list((tmp_path / "png").glob("*.png"))) == len(products)


def test_reprice_keeps_features_consistent(feats):
    from elastic.whatif import reprice

    rows = feats.head(50)
    up = reprice(rows, 0.1)
    assert np.allclose(up["price"], rows["price"] * 1.1)
    assert np.allclose(up["log_rel_price"] - rows["log_rel_price"], np.log(1.1))
    assert (up["discount"] >= 0).all()


def test_implied_elasticity_of_a_known_model():
    from elastic.whatif import implied_elasticity

    class ConstantElasticity:
        def predict(self, df):
            return 100 * (df["price"].to_numpy() / 2.0) ** -1.5

    rows = pd.DataFrame({"product": ["A"] * 3, "price": [2.0, 2.0, 1.8], "ref_price": [2.0] * 3})
    assert implied_elasticity(ConstantElasticity(), rows)["A"] == pytest.approx(-1.5)
