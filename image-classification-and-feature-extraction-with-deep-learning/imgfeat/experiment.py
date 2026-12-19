"""Label-budget experiment for the transfer task, over several seeds."""
from __future__ import annotations

import time

import pandas as pd

from .transfer import compare, pretrain

METHODS = ["pixels", "scratch", "probe", "finetune"]


def run(budgets=(5, 10, 20), seeds=(0, 1, 2)):
    t0 = time.perf_counter()
    backbone, info = pretrain(seed=0)
    rows = [compare(backbone, k, seed=s) for k in budgets for s in seeds]
    return pd.DataFrame(rows), {"source_test_acc": info["source_test_acc"],
                                "minutes": (time.perf_counter() - t0) / 60}


def to_markdown(results: pd.DataFrame, meta: dict) -> str:
    mean = results.groupby("per_class")[METHODS].mean()
    sd = results.groupby("per_class")[METHODS].std()
    lines = ["# Transfer experiment: digits 0-4 -> digits 5-9", "",
             f"Backbone pretrained on digits 0-4 (source test accuracy {meta['source_test_acc']:.3f}). "
             f"Target: digits 5-9, test split of 269 images; mean +/- sd over {results['seed'].nunique()} "
             "seeds (different labelled subsets, 10 validation images per class). "
             f"Whole run {meta['minutes']:.1f} min on CPU. Regenerate with `python -m imgfeat experiment --write`.",
             "", "| Labels per class | Pixels + logistic | CNN from scratch | Frozen features + logistic | Fine-tuned |",
             "|---|---|---|---|---|"]
    for k in mean.index:
        cells = [f"{mean.loc[k, m]:.3f} +/- {sd.loc[k, m]:.3f}" for m in METHODS]
        lines.append(f"| {k} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"
