"""Training loop for the transformer classifier, with early stopping."""
from __future__ import annotations

import copy
import time

import numpy as np
import torch
from sklearn.metrics import f1_score
from torch import nn

from .data import SENTIMENTS, URGENCIES
from .model import TicketEncoder
from .text import Vocab

LABELS = {"sentiment": SENTIMENTS, "urgency": URGENCIES}


def _tensors(df, vocab: Vocab, max_len: int):
    ids = torch.tensor([vocab.encode(t, max_len) for t in df["text"]], dtype=torch.long)
    ys = {task: torch.tensor([labels.index(v) for v in df[task]], dtype=torch.long)
          for task, labels in LABELS.items()}
    return ids, ys


class TransformerClassifier:
    name = "transformer"

    def __init__(self, epochs: int = 12, batch_size: int = 64, lr: float = 2e-3,
                 max_len: int = 48, patience: int = 3, seed: int = 0, verbose: bool = False, **model_kw):
        self.epochs = epochs
        self.batch_size = batch_size
        self.lr = lr
        self.max_len = max_len
        self.patience = patience
        self.seed = seed
        self.verbose = verbose
        self.model_kw = model_kw

    def _macro_f1(self, ids, ys) -> float:
        preds = self._predict_ids(ids)
        return float(np.mean([f1_score(ys[t].numpy(), preds[t], average="macro") for t in LABELS]))

    def fit(self, train_df, val_df) -> "TransformerClassifier":
        torch.manual_seed(self.seed)
        self.vocab_ = Vocab.build(train_df["text"])
        self.model_ = TicketEncoder(len(self.vocab_), max_len=self.max_len, **self.model_kw)
        x_tr, y_tr = _tensors(train_df, self.vocab_, self.max_len)
        x_va, y_va = _tensors(val_df, self.vocab_, self.max_len)

        opt = torch.optim.AdamW(self.model_.parameters(), lr=self.lr, weight_decay=0.01)
        loss_fn = nn.CrossEntropyLoss()
        best, best_state, bad = -1.0, None, 0
        self.history_ = []
        gen = torch.Generator().manual_seed(self.seed)
        for epoch in range(1, self.epochs + 1):
            t0 = time.perf_counter()
            self.model_.train()
            order = torch.randperm(len(x_tr), generator=gen)
            total = 0.0
            for i in range(0, len(order), self.batch_size):
                b = order[i:i + self.batch_size]
                out = self.model_(x_tr[b])
                loss = sum(loss_fn(out[t], y_tr[t][b]) for t in LABELS)
                opt.zero_grad()
                loss.backward()
                opt.step()
                total += loss.item() * len(b)
            val_f1 = self._macro_f1(x_va, y_va)
            self.history_.append({"epoch": epoch, "train_loss": total / len(x_tr),
                                  "val_macro_f1": val_f1, "seconds": time.perf_counter() - t0})
            if self.verbose:
                h = self.history_[-1]
                print(f"  epoch {epoch:>2}  loss {h['train_loss']:.3f}  val F1 {val_f1:.3f}  {h['seconds']:.1f}s")
            if val_f1 > best:
                best, best_state, bad = val_f1, copy.deepcopy(self.model_.state_dict()), 0
            else:
                bad += 1
                if bad >= self.patience:
                    break
        self.model_.load_state_dict(best_state)
        self.best_val_f1_ = best
        return self

    @torch.no_grad()
    def _logits(self, ids) -> dict[str, torch.Tensor]:
        self.model_.eval()
        outs = [self.model_(ids[i:i + 512]) for i in range(0, len(ids), 512)]
        return {t: torch.cat([o[t] for o in outs]) for t in LABELS}

    def _predict_ids(self, ids) -> dict[str, np.ndarray]:
        return {t: v.argmax(1).numpy() for t, v in self._logits(ids).items()}

    def _encode(self, texts) -> torch.Tensor:
        return torch.tensor([self.vocab_.encode(t, self.max_len) for t in texts], dtype=torch.long)

    def predict(self, texts) -> dict[str, list[str]]:
        preds = self._predict_ids(self._encode(list(texts)))
        return {t: [LABELS[t][i] for i in p] for t, p in preds.items()}

    def predict_proba(self, texts) -> dict[str, list[dict[str, float]]]:
        logits = self._logits(self._encode(list(texts)))
        return {t: [dict(zip(LABELS[t], map(float, row))) for row in v.softmax(1).numpy()]
                for t, v in logits.items()}
