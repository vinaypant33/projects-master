"""Command line: python -m dfp {generate,backtest,run,predict}."""
from __future__ import annotations

import argparse
import logging
import sys

import pandas as pd

from .backtest import backtest, leaderboard
from .config import load_config
from .data import generate
from .io import load_history


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="dfp", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="write the synthetic history to CSV")
    g.add_argument("--out", default="history.csv")
    g.add_argument("--skus", type=int, default=8)
    g.add_argument("--days", type=int, default=730)
    g.add_argument("--seed", type=int, default=42)

    for name, text in (("backtest", "compare models with a rolling-origin backtest"),
                       ("run", "backtest, pick the best model, forecast and write a run folder")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--config", default="config/pipeline.json")
        p.add_argument("--history", help="CSV of history instead of synthetic data")
        p.add_argument("--models", nargs="+")
        p.add_argument("--horizon", type=int)
        p.add_argument("--folds", type=int)
        if name == "run":
            p.add_argument("--promo-plan", help="CSV with date, site, sku, price of planned promotions")
            p.add_argument("--out", dest="output_dir")

    pr = sub.add_parser("predict", help="forecast fresh history with the model from an earlier run")
    pr.add_argument("run_dir")
    pr.add_argument("--history", required=True, help="CSV with the latest history")
    pr.add_argument("--horizon", type=int)
    pr.add_argument("--promo-plan")
    pr.add_argument("--out", default="forecast.csv")

    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if args.cmd == "generate":
        df = generate(n_skus=args.skus, days=args.days, seed=args.seed)
        df.to_csv(args.out, index=False)
        print(f"wrote {len(df):,} rows to {args.out}")
        return 0

    if args.cmd == "predict":
        from .pipeline import predict
        history = load_history({"source": "csv", "path": args.history})
        plan = pd.read_csv(args.promo_plan) if args.promo_plan else None
        forecast = predict(args.run_dir, history, args.horizon, plan)
        forecast.to_csv(args.out, index=False)
        print(f"wrote {len(forecast):,} forecast rows to {args.out}")
        return 0

    cfg = load_config(args.config, models=args.models, horizon=args.horizon, folds=args.folds,
                      output_dir=getattr(args, "output_dir", None))
    if args.history:
        cfg["data"] = {"source": "csv", "path": args.history}

    if args.cmd == "backtest":
        history = load_history(cfg["data"])
        board = leaderboard(backtest(history, cfg["models"], cfg["horizon"], cfg["folds"], cfg["params"]))
        print(board.to_string(index=False, float_format=lambda v: f"{v:.3f}"))
        return 0

    from .pipeline import run
    plan = pd.read_csv(args.promo_plan) if args.promo_plan else None
    result = run(cfg, promo_plan=plan)
    s = result["summary"]
    print(f"best model: {s['best_model']} (backtest WAPE {s['best_wape']:.3f})")
    print(f"forecast {s['forecast_start']} .. {s['forecast_end']} -> {result['run_dir']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
