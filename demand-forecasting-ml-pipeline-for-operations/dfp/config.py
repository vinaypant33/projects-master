"""Pipeline configuration: a JSON file with defaults for anything left out."""
from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

DEFAULTS = {
    "data": {"source": "synthetic", "n_skus": 8, "days": 730, "start": "2023-01-01", "seed": 42},
    "horizon": 28,
    "folds": 3,
    "models": ["seasonal_naive", "moving_average", "ridge", "random_forest", "xgboost"],
    "params": {},
    "interval": [0.1, 0.9],
    "output_dir": "runs",
}


def load_config(path: str | Path | None = None, **overrides) -> dict:
    cfg = deepcopy(DEFAULTS)
    if path:
        user = json.loads(Path(path).read_text())
        for key, value in user.items():
            if isinstance(value, dict) and isinstance(cfg.get(key), dict):
                cfg[key] = {**cfg[key], **value}
            else:
                cfg[key] = value
    for key, value in overrides.items():
        if value is not None:
            cfg[key] = value
    validate(cfg)
    return cfg


def validate(cfg: dict) -> None:
    if cfg["horizon"] < 1 or cfg["folds"] < 1:
        raise ValueError("horizon and folds must be positive")
    lower, upper = cfg["interval"]
    if not 0 < lower < upper < 1:
        raise ValueError("interval must be two quantiles with 0 < lower < upper < 1")
    if cfg["data"]["source"] not in ("synthetic", "csv"):
        raise ValueError("data.source must be 'synthetic' or 'csv'")
