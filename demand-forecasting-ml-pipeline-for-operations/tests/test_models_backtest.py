import numpy as np
import pandas as pd
import pytest

from dfp.backtest import backtest, fit_model, leaderboard, origins
from dfp.forecast import recursive_forecast
from dfp.intervals import apply_intervals, coverage, fit_intervals
from dfp.metrics import bias, wape
from dfp.models import make_model


def test_wape_and_bias():
    assert wape([10, 10], [8, 12]) == pytest.approx(0.2)
    assert bias([10, 10], [12, 12]) == pytest.approx(0.2)
    assert bias([10, 10], [8, 8]) < 0


def test_unknown_model_is_rejected():
    with pytest.raises(KeyError):
        make_model("prophet")


def test_seasonal_naive_repeats_last_week(small):
    history = small[small["date"] < "2023-07-01"]
    future = small[(small["date"] >= "2023-07-01") & (small["date"] < "2023-07-15")].drop(columns="units")
    model, cats = fit_model("seasonal_naive", history)
    fc = recursive_forecast(model, history, future, cats)
    s = fc[(fc["site"] == "north") & (fc["sku"] == "SKU-001")].sort_values("date")["forecast"].to_numpy()
    assert np.allclose(s[:7], s[7:14])
    last_week = history[(history["site"] == "north") & (history["sku"] == "SKU-001")]["units"].tail(7)
    assert np.allclose(s[:7], last_week.to_numpy())


@pytest.mark.parametrize("name", ["ridge", "random_forest", "xgboost"])
def test_learned_models_forecast_every_row(small, name):
    history = small[small["date"] < "2023-07-01"]
    future = small[(small["date"] >= "2023-07-01") & (small["date"] < "2023-07-11")].drop(columns="units")
    params = {"random_forest": {"n_estimators": 20}, "xgboost": {"n_estimators": 50}}.get(name, {})
    model, cats = fit_model(name, history, params)
    fc = recursive_forecast(model, history, future, cats)
    assert len(fc) == len(future)
    assert fc["forecast"].notna().all() and (fc["forecast"] >= 0).all()


def test_backtest_windows_follow_their_origin(small):
    preds = backtest(small, ["moving_average"], horizon=14, folds=3)
    assert preds["step"].between(1, 14).all()
    assert preds.groupby("fold")["date"].nunique().eq(14).all()
    starts = origins(small, 14, 3)
    assert starts == sorted(starts) and starts[-1] + pd.Timedelta(days=14) == small["date"].max()


def test_leaderboard_is_sorted_by_wape(small):
    board = leaderboard(backtest(small, ["seasonal_naive", "moving_average"], horizon=14, folds=2))
    assert list(board["wape"]) == sorted(board["wape"])


def test_intervals_bracket_the_forecast(small):
    preds = backtest(small, ["moving_average"], horizon=14, folds=3)
    table = fit_intervals(preds)
    assert (table["lower_mult"] < 1).all() and (table["upper_mult"] > 1).all()
    origin = pd.Timestamp("2023-07-01")
    fc = pd.DataFrame({"date": pd.date_range(origin + pd.Timedelta(days=1), periods=14), "forecast": 100.0})
    out = apply_intervals(fc, table, origin)
    assert (out["lower"] <= out["forecast"]).all() and (out["forecast"] <= out["upper"]).all()
    assert 0.0 <= coverage(preds) <= 1.0


def test_horizon_buckets_are_ordered():
    from dfp.intervals import bucket

    b = bucket(pd.Series([1, 7, 8, 14, 15, 28]))
    assert list(b.astype(str)) == ["1-7d", "1-7d", "8-14d", "8-14d", "15d+", "15d+"]
    assert list(b.cat.categories) == ["1-7d", "8-14d", "15d+"]
