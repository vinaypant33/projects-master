import json

import pandas as pd
import pytest

from dfp.config import load_config
from dfp.io import future_frame
from dfp.pipeline import run


def test_config_merges_defaults_and_overrides(tmp_path):
    path = tmp_path / "cfg.json"
    path.write_text(json.dumps({"data": {"days": 300}, "horizon": 7}))
    cfg = load_config(path, folds=2)
    assert cfg["data"]["days"] == 300 and cfg["data"]["seed"] == 42
    assert cfg["horizon"] == 7 and cfg["folds"] == 2


def test_config_rejects_bad_interval():
    with pytest.raises(ValueError):
        load_config(interval=[0.9, 0.1])


def test_future_frame_applies_promo_plan(small):
    plan = pd.DataFrame({"date": ["2023-07-20"], "site": ["north"], "sku": ["SKU-001"], "price": [1.0]})
    future = future_frame(small, 7, plan)
    assert len(future) == 4 * 7
    row = future[(future["date"] == "2023-07-20") & (future["site"] == "north") & (future["sku"] == "SKU-001")]
    assert row["promo"].item() == 1 and row["price"].item() == 1.0
    assert future["promo"].sum() == 1


def test_pipeline_writes_a_complete_run(tmp_path):
    cfg = load_config(data={"source": "synthetic", "n_skus": 2, "days": 200, "start": "2023-01-01", "seed": 3},
                      models=["seasonal_naive", "moving_average", "ridge"], horizon=14, folds=2,
                      output_dir=str(tmp_path))
    result = run(cfg)
    manifest = json.loads((result["run_dir"] / "manifest.json").read_text())
    assert manifest["best_model"] == result["leaderboard"].loc[0, "model"]
    assert manifest["data"]["rows"] == len(result["history"])
    forecast = pd.read_csv(result["run_dir"] / "forecast.csv")
    assert len(forecast) == manifest["data"]["series"] * 14
    assert (forecast["lower"] <= forecast["upper"]).all()
    report = (result["run_dir"] / "report.md").read_text(encoding="utf-8")
    assert "## Backtest leaderboard" in report and manifest["best_model"] in report


def test_predict_reuses_a_saved_run(tmp_path, small):
    from dfp.pipeline import predict

    cfg = load_config(data={"source": "synthetic", "n_skus": 2, "days": 200, "start": "2023-01-01", "seed": 7},
                      models=["moving_average", "ridge"], horizon=7, folds=2, output_dir=str(tmp_path))
    result = run(cfg)
    later = small[small["date"] <= "2023-07-10"]
    fc = predict(result["run_dir"], later, horizon=5)
    assert len(fc) == 4 * 5 and fc["date"].min() == pd.Timestamp("2023-07-11")
    with pytest.raises(ValueError, match="not seen"):
        predict(result["run_dir"], later.assign(sku="SKU-999"))
