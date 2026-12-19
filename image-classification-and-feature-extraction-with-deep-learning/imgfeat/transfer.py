"""Transfer learning: pretrain on the source task, adapt to the target task.

Pretrained ImageNet weights cannot be downloaded here, so the "pretrained"
backbone is trained locally on digits 0-4 and reused for digits 5-9. Four ways
to solve the target task with few labels are compared:

- pixels:     logistic regression on raw pixels (no deep learning)
- scratch:    the same CNN trained from random weights on the target labels only
- probe:      frozen pretrained backbone, logistic regression on pooled conv features
- finetune:   pretrained backbone + new head on the pooled conv features; head
              trained first, then all layers at a lower learning rate (the usual
              two-stage fine-tuning recipe)

With 25-50 training images an epoch is only a few optimizer steps, so the
few-shot runs use batches of 16 and the same total number of steps for the
scratch and fine-tuned models.
"""
from __future__ import annotations

import copy

from .data import SOURCE_CLASSES, TARGET_CLASSES, few_shot, load, split, task
from .features import extract, linear_probe
from .model import Backbone, Classifier
from .train import accuracy, fit
from .transforms import to_tensor


def pretrain(epochs: int = 25, seed: int = 0, verbose: bool = False):
    X, y = load()
    Xs, ys = task(X, y, SOURCE_CLASSES)
    tr, va, te = split(ys, seed=seed)
    xs = to_tensor(Xs)
    model = Classifier(len(SOURCE_CLASSES))
    history = fit(model, xs[tr], ys[tr], xs[va], ys[va], epochs=epochs, seed=seed, verbose=verbose)
    return model.backbone, {"source_test_acc": accuracy(model, xs[te], ys[te]), "history": history}


FEW_SHOT_BATCH = 16


def finetune(backbone: Backbone, x_tr, y_tr, x_va, y_va, n_classes: int, head_epochs: int = 30,
             full_epochs: int = 30, seed: int = 0) -> Classifier:
    model = Classifier(n_classes, copy.deepcopy(backbone), head_input="conv")
    # stage 1: train only the new head on frozen features (no early stop: the head is tiny)
    fit(model, x_tr, y_tr, x_va, y_va, epochs=head_epochs, lr=3e-3, params=model.head.parameters(),
        batch_size=FEW_SHOT_BATCH, patience=head_epochs, seed=seed)
    # stage 2: unfreeze everything, smaller learning rate
    fit(model, x_tr, y_tr, x_va, y_va, epochs=full_epochs, lr=1e-3, batch_size=FEW_SHOT_BATCH, seed=seed)
    return model


def compare(backbone: Backbone, per_class: int, seed: int = 0, val_per_class: int = 10) -> dict:
    """Target-task test accuracy of each approach with `per_class` labelled images per class.

    The validation set is kept small and also few-shot (val_per_class images per
    class), as it would be when labels are scarce.
    """
    X, y = load()
    Xt, yt = task(X, y, TARGET_CLASSES)
    tr_all, va_all, te = split(yt, seed=0)
    tr = few_shot(yt, tr_all, per_class, seed=seed)
    va = few_shot(yt, va_all, val_per_class, seed=seed)
    xt = to_tensor(Xt)
    n = len(TARGET_CLASSES)
    flat = Xt.reshape(len(Xt), -1)
    out = {"per_class": per_class, "seed": seed,
           "pixels": linear_probe(flat[tr], yt[tr], flat[te], yt[te])}

    scratch = Classifier(n)
    fit(scratch, xt[tr], yt[tr], xt[va], yt[va], epochs=60, batch_size=FEW_SHOT_BATCH, seed=seed)
    out["scratch"] = accuracy(scratch, xt[te], yt[te])

    z = extract(backbone, xt)
    out["probe"] = linear_probe(z[tr], yt[tr], z[te], yt[te])
    out["finetune"] = accuracy(finetune(backbone, xt[tr], yt[tr], xt[va], yt[va], n, seed=seed), xt[te], yt[te])
    return out

