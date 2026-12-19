"""Command line: python -m imgfeat {train,evaluate,features,transfer,experiment} ..."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import torch

from .data import load, split
from .model import Classifier
from .transforms import to_tensor


def _load_model(path) -> Classifier:
    model = Classifier(10)
    model.load_state_dict(torch.load(path, weights_only=True))
    return model.eval()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="imgfeat", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    t = sub.add_parser("train", help="train the 10-class digit classifier")
    t.add_argument("--epochs", type=int, default=30)
    t.add_argument("--no-augment", action="store_true")
    t.add_argument("--out", default="out")

    e = sub.add_parser("evaluate", help="test accuracy, per-class report and confusion matrix")
    e.add_argument("--model", default="out/model.pt")
    e.add_argument("--out", default="out")

    f = sub.add_parser("features", help="judge the trained backbone as a feature extractor")
    f.add_argument("--model", default="out/model.pt")

    tr = sub.add_parser("transfer", help="pretrain on digits 0-4, adapt to 5-9 with few labels")
    tr.add_argument("--per-class", type=int, nargs="+", default=[5, 10])
    tr.add_argument("--seed", type=int, default=0)

    x_ = sub.add_parser("experiment", help="transfer comparison over label budgets and seeds")
    x_.add_argument("--write", action="store_true", help="write docs/results.md")

    args = p.parse_args(argv)
    X, y = load()
    x = to_tensor(X)
    tr_idx, va_idx, te_idx = split(y)

    if args.command == "train":
        from .plots import training_curves
        from .train import accuracy, fit

        model = Classifier(10)
        history = fit(model, x[tr_idx], y[tr_idx], x[va_idx], y[va_idx], epochs=args.epochs,
                      augment=not args.no_augment, verbose=True)
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        torch.save(model.state_dict(), out / "model.pt")
        (out / "history.json").write_text(json.dumps(history, indent=1), encoding="utf-8")
        training_curves(history, out / "curves.png")
        best = min(history, key=lambda h: h["val_loss"])
        print(f"best epoch {best['epoch']}: val loss {best['val_loss']:.3f}, val acc {best['val_acc']:.3f}; "
              f"test acc {accuracy(model, x[te_idx], y[te_idx]):.3f}; saved {out / 'model.pt'}")

    elif args.command == "evaluate":
        from sklearn.metrics import classification_report, confusion_matrix

        from .plots import confusion
        from .train import predict_logits

        model = _load_model(args.model)
        pred = predict_logits(model, x[te_idx]).argmax(1).numpy()
        print(classification_report(y[te_idx], pred, digits=3))
        cm = confusion_matrix(y[te_idx], pred)
        Path(args.out).mkdir(parents=True, exist_ok=True)
        confusion(cm, list(range(10)), Path(args.out) / "confusion.png")
        wrong = np.flatnonzero(pred != y[te_idx])
        print(f"{len(wrong)} of {len(te_idx)} test images wrong; confusion matrix in {args.out}/confusion.png")

    elif args.command == "features":
        from .features import extract, knn_accuracy, linear_probe, separation

        backbone = _load_model(args.model).backbone
        flat = X.reshape(len(X), -1)
        rows = [("raw pixels", flat), ("CNN embedding (64-d)", extract(backbone, x, layer="embedding")),
                ("CNN conv features (256-d)", extract(backbone, x))]
        print(f"{'features':<28}{'linear probe':>14}{'5-NN':>8}{'silhouette':>12}")
        for name, z in rows:
            print(f"{name:<28}{linear_probe(z[tr_idx], y[tr_idx], z[te_idx], y[te_idx]):>14.3f}"
                  f"{knn_accuracy(z[tr_idx], y[tr_idx], z[te_idx], y[te_idx]):>8.3f}"
                  f"{separation(z[te_idx], y[te_idx]):>12.3f}")

    elif args.command == "transfer":
        from .transfer import compare, pretrain

        backbone, info = pretrain(seed=args.seed)
        print(f"pretrained on digits 0-4: source test accuracy {info['source_test_acc']:.3f}")
        print(f"{'labels/class':>12}{'pixels':>9}{'scratch':>9}{'probe':>9}{'finetune':>10}")
        for k in args.per_class:
            r = compare(backbone, k, seed=args.seed)
            print(f"{k:>12}{r['pixels']:>9.3f}{r['scratch']:>9.3f}{r['probe']:>9.3f}{r['finetune']:>10.3f}")

    elif args.command == "experiment":
        from .experiment import run, to_markdown

        md = to_markdown(*run())
        if args.write:
            out = Path(__file__).resolve().parent.parent / "docs" / "results.md"
            out.parent.mkdir(exist_ok=True)
            out.write_text(md, encoding="utf-8")
            print(f"wrote {out}")
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
