"""Save and load trained classifiers.

The baseline is pickled. The transformer is saved as a state dict plus its
vocabulary and settings, so loading it does not depend on pickled classes.
"""
from __future__ import annotations

import json
import pickle
from pathlib import Path

import torch

from .baseline import BaselineClassifier
from .model import TicketEncoder
from .text import PAD, UNK, Vocab
from .train import TransformerClassifier


def save(clf, directory) -> Path:
    d = Path(directory)
    d.mkdir(parents=True, exist_ok=True)
    if isinstance(clf, BaselineClassifier):
        with open(d / "baseline.pkl", "wb") as f:
            pickle.dump(clf, f)
        meta = {"kind": "baseline"}
    else:
        torch.save(clf.model_.state_dict(), d / "transformer.pt")
        meta = {"kind": "transformer", "max_len": clf.max_len, "model_kw": clf.model_kw,
                "vocab": clf.vocab_.itos[2:], "best_val_f1": clf.best_val_f1_,
                "history": clf.history_}
    (d / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return d


def load(directory):
    d = Path(directory)
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    if meta["kind"] == "baseline":
        with open(d / "baseline.pkl", "rb") as f:
            return pickle.load(f)
    clf = TransformerClassifier(max_len=meta["max_len"], **meta["model_kw"])
    clf.vocab_ = Vocab(meta["vocab"])
    assert clf.vocab_.itos[:2] == [PAD, UNK]
    clf.model_ = TicketEncoder(len(clf.vocab_), max_len=meta["max_len"], **meta["model_kw"])
    clf.model_.load_state_dict(torch.load(d / "transformer.pt", weights_only=True))
    clf.model_.eval()
    clf.best_val_f1_ = meta["best_val_f1"]
    clf.history_ = meta["history"]
    return clf
