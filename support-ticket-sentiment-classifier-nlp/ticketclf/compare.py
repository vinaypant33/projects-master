"""Train both models on several generated datasets and compare them."""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from .baseline import BaselineClassifier
from .data import generate, split
from .evaluate import evaluate
from .train import TransformerClassifier


def compare(seeds=(0, 1, 2), n: int = 6000):
    rows, errors = [], None
    for seed in seeds:
        tr, va, te = split(generate(n=n, seed=seed), seed=seed)
        for clf in (BaselineClassifier(), TransformerClassifier(seed=seed)):
            t0 = time.perf_counter()
            clf.fit(tr, va)
            fit_s = time.perf_counter() - t0
            preds = clf.predict(te["text"])
            r = evaluate(te, preds)
            rows.append({"model": clf.name, "seed": seed, "fit_seconds": fit_s,
                         "sentiment_f1": r["sentiment"]["macro_f1"],
                         "urgency_f1": r["urgency"]["macro_f1"],
                         "epochs": len(getattr(clf, "history_", [])) or None})
            if clf.name == "transformer" and errors is None:
                wrong = te.assign(pred_urgency=preds["urgency"])
                errors = wrong[wrong["urgency"] != wrong["pred_urgency"]].head(8)
    return pd.DataFrame(rows), errors


def to_markdown(results: pd.DataFrame, errors: pd.DataFrame) -> str:
    g = results.groupby("model", sort=False)
    lines = ["# Model comparison", "",
             f"Test-split macro F1, mean and sd over {results['seed'].nunique()} generated datasets "
             "of 6,000 tickets (70/15/15 split). CPU only. "
             "Regenerate with `python -m ticketclf compare --write`.", "",
             "| Model | Sentiment F1 | Urgency F1 | Fit time (s) |", "|---|---|---|---|"]
    for name, d in g:
        lines.append(f"| {name} | {d.sentiment_f1.mean():.3f} +/- {d.sentiment_f1.std():.3f} | "
                     f"{d.urgency_f1.mean():.3f} +/- {d.urgency_f1.std():.3f} | {d.fit_seconds.mean():.1f} |")
    lines += ["", "Per run:", "", "| Model | Seed | Sentiment F1 | Urgency F1 | Epochs |", "|---|---|---|---|---|"]
    for r in results.itertuples():
        ep = "" if r.epochs is None or np.isnan(r.epochs) else int(r.epochs)
        lines.append(f"| {r.model} | {r.seed} | {r.sentiment_f1:.3f} | {r.urgency_f1:.3f} | {ep} |")
    lines += ["", "Sample urgency errors from the transformer (seed 0):", "",
              "| Ticket | True | Predicted |", "|---|---|---|"]
    for r in errors.itertuples():
        lines.append(f"| {r.text} | {r.urgency} | {r.pred_urgency} |")
    return "\n".join(lines) + "\n"
