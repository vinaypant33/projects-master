"""Macro F1, per-class report and confusion matrices for both labels."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, precision_recall_fscore_support

from .data import SENTIMENTS, URGENCIES

LABELS = {"sentiment": SENTIMENTS, "urgency": URGENCIES}


def evaluate(df, predictions: dict[str, list[str]]) -> dict:
    report = {}
    for task, labels in LABELS.items():
        y_true, y_pred = list(df[task]), predictions[task]
        p, r, f, s = precision_recall_fscore_support(y_true, y_pred, labels=labels, zero_division=0)
        report[task] = {
            "macro_f1": float(f1_score(y_true, y_pred, labels=labels, average="macro")),
            "accuracy": float(np.mean(np.array(y_true) == np.array(y_pred))),
            "per_class": {lab: {"precision": float(p[i]), "recall": float(r[i]),
                                "f1": float(f[i]), "support": int(s[i])}
                          for i, lab in enumerate(labels)},
            "confusion": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
        }
    return report


def format_report(report: dict) -> str:
    lines = []
    for task, r in report.items():
        labels = LABELS[task]
        lines.append(f"{task}: macro F1 {r['macro_f1']:.3f}, accuracy {r['accuracy']:.3f}")
        lines.append(f"  {'class':<10}{'prec':>7}{'rec':>7}{'f1':>7}{'n':>6}")
        for lab in labels:
            c = r["per_class"][lab]
            lines.append(f"  {lab:<10}{c['precision']:>7.3f}{c['recall']:>7.3f}{c['f1']:>7.3f}{c['support']:>6}")
        lines.append("  confusion (rows = true): " + " ".join(f"{lab[:3]}" for lab in labels))
        for lab, row in zip(labels, r["confusion"]):
            lines.append(f"    {lab:<10}" + " ".join(f"{v:>4}" for v in row))
    return "\n".join(lines)
