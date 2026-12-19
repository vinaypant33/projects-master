import numpy as np
import pandas as pd

from dfp.data import generate
from dfp.features import FEATURES, build_features, lag_names, training_rows


def test_generator_is_reproducible_and_non_negative(small):
    again = generate(n_skus=2, sites=("north", "south"), days=200, seed=7)
    pd.testing.assert_frame_equal(small, again)
    assert (small["units"] >= 0).all()
    assert len(small) == 2 * 2 * 200


def test_promotions_lower_the_price(small):
    promo = small[small["promo"] == 1]
    regular = small.groupby(["site", "sku"])["price"].transform("max")[small["promo"] == 1]
    assert len(promo) > 0
    assert (promo["price"] < regular).all()


def test_lags_and_rolling_windows_only_use_the_past(small):
    feats, _ = build_features(small)
    s = feats[(feats["site"] == "north") & (feats["sku"] == "SKU-001")].reset_index(drop=True)
    i = 60
    assert s.loc[i, "lag_1"] == s.loc[i - 1, "units"]
    assert s.loc[i, "lag_7"] == s.loc[i - 7, "units"]
    assert np.isclose(s.loc[i, "roll_mean_7"], s.loc[i - 7:i - 1, "units"].mean())
    assert np.isclose(s.loc[i, "roll_mean_28"], s.loc[i - 28:i - 1, "units"].mean())


def test_lags_do_not_cross_series(small):
    feats, _ = build_features(small)
    first = feats.sort_values("date").groupby(["site", "sku"]).head(1)
    assert first["lag_1"].isna().all()


def test_training_rows_are_complete(small):
    rows = training_rows(build_features(small)[0])
    assert not rows[FEATURES].isna().any().any()
    assert set(lag_names()) <= set(rows.columns)


def test_category_codes_are_stable(small):
    _, cats = build_features(small)
    subset = small[small["sku"] == "SKU-002"]
    feats, _ = build_features(subset, cats)
    assert (feats["sku_code"] == cats["sku"].index("SKU-002")).all()
