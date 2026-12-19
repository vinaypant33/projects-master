import pandas as pd

from dfp.report import md_table, sparkline


def test_sparkline_spans_low_to_high():
    line = sparkline([1, 2, 3, 4, 5])
    assert len(line) == 5 and line[0] == "▁" and line[-1] == "█"
    assert sparkline([3, 3, 3]) == "▄▄▄"


def test_md_table_formats_floats():
    out = md_table(pd.DataFrame({"model": ["a"], "wape": [0.12345]}))
    assert out.splitlines()[2] == "| a | 0.123 |"


def test_series_vs_baseline_flags_losers():
    from dfp.report import series_vs_baseline

    rows = []
    for sku, (good, bad) in {"A": (10, 12), "B": (14, 11)}.items():
        rows += [{"site": "s", "sku": sku, "model": "xgboost", "units": 10, "forecast": good},
                 {"site": "s", "sku": sku, "model": "moving_average", "units": 10, "forecast": bad}]
    out = series_vs_baseline(pd.DataFrame(rows), "xgboost")
    assert list(out["sku"]) == ["B", "A"]
    assert out.loc[0, "gain"] < 0 < out.loc[1, "gain"]
    assert series_vs_baseline(pd.DataFrame(rows), "moving_average") is None
