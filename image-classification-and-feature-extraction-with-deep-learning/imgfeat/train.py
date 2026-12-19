"""Training loop with validation monitoring, a learning-rate schedule and early stopping.

Every epoch records train loss and accuracy, validation loss and accuracy,
the learning rate and the time taken, so runs can be compared and plotted.
"""
from __future__ import annotations

import copy
import time

import numpy as np
import torch
from torch import nn

from .transforms import random_affine


@torch.no_grad()
def predict_logits(model: nn.Module, x: torch.Tensor, batch: int = 512) -> torch.Tensor:
    model.eval()
    return torch.cat([model(x[i:i + batch]) for i in range(0, len(x), batch)])


def accuracy(model: nn.Module, x: torch.Tensor, y) -> float:
    return float((predict_logits(model, x).argmax(1).numpy() == np.asarray(y)).mean())


def fit(model: nn.Module, x_tr: torch.Tensor, y_tr, x_va: torch.Tensor, y_va, epochs: int = 30,
        lr: float = 3e-3, weight_decay: float = 1e-4, batch_size: int = 64, patience: int = 8,
        augment: bool = True, params=None, seed: int = 0, verbose: bool = False) -> list[dict]:
    """Train in place; restore the weights with the lowest validation loss."""
    torch.manual_seed(seed)
    gen = torch.Generator().manual_seed(seed)
    # labels as int64 whatever the caller passed (numpy ints are int32 on Windows)
    y_tr_t = torch.as_tensor(np.asarray(y_tr), dtype=torch.long)
    y_va_t = torch.as_tensor(np.asarray(y_va), dtype=torch.long)
    opt = torch.optim.AdamW(params if params is not None else model.parameters(), lr=lr,
                            weight_decay=weight_decay)
    sched = torch.optim.lr_scheduler.OneCycleLR(
        opt, max_lr=lr, total_steps=epochs * max(1, int(np.ceil(len(x_tr) / batch_size))))
    loss_fn = nn.CrossEntropyLoss()
    best, best_state, bad, history = float("inf"), None, 0, []
    for epoch in range(1, epochs + 1):
        t0 = time.perf_counter()
        model.train()
        order = torch.randperm(len(x_tr), generator=gen)
        total, correct = 0.0, 0
        for i in range(0, len(order), batch_size):
            b = order[i:i + batch_size]
            xb = random_affine(x_tr[b], generator=gen) if augment else x_tr[b]
            out = model(xb)
            loss = loss_fn(out, y_tr_t[b])
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            total += loss.item() * len(b)
            correct += int((out.argmax(1) == y_tr_t[b]).sum())
        val_logits = predict_logits(model, x_va)
        val_loss = float(loss_fn(val_logits, y_va_t))
        h = {"epoch": epoch, "train_loss": total / len(x_tr), "train_acc": correct / len(x_tr),
             "val_loss": val_loss, "val_acc": float((val_logits.argmax(1) == y_va_t).float().mean()),
             "lr": opt.param_groups[0]["lr"], "seconds": time.perf_counter() - t0}
        history.append(h)
        if verbose:
            print(f"  epoch {epoch:>2}  loss {h['train_loss']:.3f}  acc {h['train_acc']:.3f}  "
                  f"val loss {val_loss:.3f}  val acc {h['val_acc']:.3f}  lr {h['lr']:.2e}")
        if val_loss < best - 1e-4:
            best, best_state, bad = val_loss, copy.deepcopy(model.state_dict()), 0
        else:
            bad += 1
            if bad >= patience:
                break
    model.load_state_dict(best_state)
    return history
