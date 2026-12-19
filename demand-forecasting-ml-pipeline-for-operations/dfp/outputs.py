"""Write a pipeline run to its own folder with a manifest describing it."""
from __future__ import annotations

import hashlib
import json
import pickle
import platform
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import __version__


def data_fingerprint(df: pd.DataFrame) -> str:
    digest = hashlib.sha256(pd.util.hash_pandas_object(df, index=False).values.tobytes())
    return digest.hexdigest()[:16]


def new_run_dir(root: str | Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = Path(root) / stamp
    suffix = 1
    while path.exists():
        path = Path(root) / f"{stamp}-{suffix}"
        suffix += 1
    path.mkdir(parents=True)
    return path


def write_run(run_dir: Path, *, config: dict, history: pd.DataFrame, tables: dict[str, pd.DataFrame],
              model, categories: dict, summary: dict) -> Path:
    for name, table in tables.items():
        table.to_csv(run_dir / f"{name}.csv", index=False)
    bundle = {"model": model, "categories": categories, "intervals": tables.get("intervals")}
    with open(run_dir / "model.pkl", "wb") as fh:
        pickle.dump(bundle, fh)
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "package_version": __version__,
        "python": platform.python_version(),
        "config": config,
        "data": {
            "rows": int(len(history)),
            "series": int(history[["site", "sku"]].drop_duplicates().shape[0]),
            "first_date": str(history["date"].min().date()),
            "last_date": str(history["date"].max().date()),
            "fingerprint": data_fingerprint(history),
        },
        "files": sorted(f"{name}.csv" for name in tables) + ["model.pkl"],
        **summary,
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, default=str))
    return run_dir


def load_run(run_dir: str | Path) -> tuple[dict, dict]:
    """Return (manifest, bundle) for a run folder written by write_run.

    Only load run folders you produced yourself: the bundle is a pickle.
    """
    run_dir = Path(run_dir)
    manifest = json.loads((run_dir / "manifest.json").read_text())
    with open(run_dir / "model.pkl", "rb") as fh:
        bundle = pickle.load(fh)
    return manifest, bundle
