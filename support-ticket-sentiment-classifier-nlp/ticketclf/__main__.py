"""Command line: python -m ticketclf {generate,train,evaluate,predict,compare,serve} ..."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from .data import generate, split


def _load_splits(path: str, seed: int):
    return split(pd.read_csv(path), seed=seed)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ticketclf", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    g = sub.add_parser("generate", help="write a synthetic labelled ticket CSV")
    g.add_argument("--n", type=int, default=6000)
    g.add_argument("--seed", type=int, default=0)
    g.add_argument("--out", default="out/tickets.csv")

    t = sub.add_parser("train", help="train a classifier and save it")
    t.add_argument("--model", choices=["baseline", "transformer"], default="transformer")
    t.add_argument("--data", default="out/tickets.csv")
    t.add_argument("--out", default=None, help="model directory (default out/<model>)")
    t.add_argument("--epochs", type=int, default=12)
    t.add_argument("--seed", type=int, default=0)

    e = sub.add_parser("evaluate", help="score a saved model on the test split")
    e.add_argument("--model-dir", default="out/transformer")
    e.add_argument("--data", default="out/tickets.csv")
    e.add_argument("--seed", type=int, default=0)
    e.add_argument("--json", action="store_true")

    r = sub.add_parser("predict", help="classify ticket texts")
    r.add_argument("text", nargs="+")
    r.add_argument("--model-dir", default="out/transformer")

    c = sub.add_parser("compare", help="baseline vs transformer over three datasets")
    c.add_argument("--write", action="store_true", help="write docs/results.md")

    v = sub.add_parser("serve", help="run the Flask API")
    v.add_argument("--model-dir", default="out/transformer")
    v.add_argument("--port", type=int, default=5000)

    args = p.parse_args(argv)
    from . import persist
    from .evaluate import evaluate, format_report

    if args.command == "generate":
        df = generate(n=args.n, seed=args.seed)
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(args.out, index=False)
        print(f"wrote {len(df)} tickets to {args.out}")

    elif args.command == "train":
        tr, va, _ = _load_splits(args.data, args.seed)
        if args.model == "baseline":
            from .baseline import BaselineClassifier
            clf = BaselineClassifier().fit(tr)
        else:
            from .train import TransformerClassifier
            clf = TransformerClassifier(epochs=args.epochs, seed=args.seed, verbose=True).fit(tr, va)
        out = persist.save(clf, args.out or f"out/{args.model}")
        print(f"saved {args.model} to {out}")

    elif args.command == "evaluate":
        _, _, te = _load_splits(args.data, args.seed)
        report = evaluate(te, persist.load(args.model_dir).predict(te["text"]))
        print(json.dumps(report, indent=2) if args.json else format_report(report))

    elif args.command == "predict":
        clf = persist.load(args.model_dir)
        probs = clf.predict_proba(args.text)
        for i, text in enumerate(args.text):
            parts = []
            for task in ("sentiment", "urgency"):
                label, prob = max(probs[task][i].items(), key=lambda kv: kv[1])
                parts.append(f"{task}={label} ({prob:.2f})")
            print(f"{', '.join(parts)}  <- {text}")

    elif args.command == "compare":
        from .compare import compare, to_markdown

        md = to_markdown(*compare())
        if args.write:
            out = Path(__file__).resolve().parent.parent / "docs" / "results.md"
            out.parent.mkdir(exist_ok=True)
            out.write_text(md, encoding="utf-8")
            print(f"wrote {out}")
        print(md)

    elif args.command == "serve":
        from .api import create_app

        create_app(persist.load(args.model_dir)).run(port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
