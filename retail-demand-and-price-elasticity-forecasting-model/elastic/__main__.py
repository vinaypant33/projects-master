"""Command line: python -m elastic {simulate,elasticity,backtest,price,whatif,report} ..."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd


def _load(path: str) -> pd.DataFrame:
    return pd.read_csv(path, parse_dates=["date"])


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="elastic", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("simulate", help="write synthetic sales and product tables")
    s.add_argument("--products", type=int, default=16)
    s.add_argument("--stores", type=int, default=4)
    s.add_argument("--days", type=int, default=730)
    s.add_argument("--seed", type=int, default=7)
    s.add_argument("--out", default="out")

    e = sub.add_parser("elasticity", help="estimate own-price elasticity per product")
    e.add_argument("--data", default="out")
    e.add_argument("--naive", action="store_true", help="also fit the no-controls model")

    b = sub.add_parser("backtest", help="rolling-origin backtest of the demand models")
    b.add_argument("--data", default="out")
    b.add_argument("--folds", type=int, default=3)

    c = sub.add_parser("price", help="profit-optimal prices and sensitivity charts")
    c.add_argument("--data", default="out")
    c.add_argument("--guardrail", type=float, default=0.2, help="max relative price change")
    c.add_argument("--plots", default="out/curves", help="directory for PNG charts ('' to skip)")

    w = sub.add_parser("whatif", help="forecast the last 28 days at a different price")
    w.add_argument("--data", default="out")
    w.add_argument("--pct", type=float, default=0.05, help="relative price change, e.g. -0.1")
    w.add_argument("--model", choices=["ridge", "gbm"], default="gbm")

    r = sub.add_parser("report", help="all results as markdown")
    r.add_argument("--write", action="store_true", help="write docs/results.md")

    args = p.parse_args(argv)
    pd.set_option("display.width", 120)

    if args.command == "simulate":
        from .simulate import simulate

        sales, products = simulate(args.products, args.stores, args.days, args.seed)
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        sales.to_csv(out / "sales.csv", index=False)
        products.to_csv(out / "products.csv", index=False)
        print(f"wrote {len(sales)} sales rows for {len(products)} products to {out}")

    elif args.command == "elasticity":
        from .elasticity import compare_to_truth, estimate
        from .features import add_calendar

        sales = add_calendar(_load(f"{args.data}/sales.csv"))
        products = pd.read_csv(f"{args.data}/products.csv")
        for controls in ([False, True] if args.naive else [True]):
            m = compare_to_truth(estimate(sales, controls=controls), products)
            label = "with controls" if controls else "naive (price only)"
            print(f"\n{label}: MAE {m['error'].abs().mean():.3f}, mean error {m['error'].mean():+.3f}, "
                  f"95% CI covers truth for {m['covered'].sum()}/{len(m)} products")
            print(m[["product", "category", "true_elasticity", "elasticity", "se"]].round(3).to_string(index=False))

    elif args.command == "backtest":
        from .backtest import backtest, summarize
        from .features import build

        metrics, _ = backtest(build(_load(f"{args.data}/sales.csv")), n_folds=args.folds)
        print(metrics.round(3).to_string(index=False))
        print("\nmean over folds:")
        print(summarize(metrics).round(3).to_string())

    elif args.command == "price":
        from .curves import recommendations
        from .elasticity import estimate
        from .features import add_calendar

        sales = add_calendar(_load(f"{args.data}/sales.csv"))
        products = pd.read_csv(f"{args.data}/products.csv")
        est = estimate(sales)
        rec = recommendations(products, est[["product", "elasticity"]], sales, args.guardrail)
        print(rec.round(3).to_string(index=False))
        if args.plots:
            from .plots import plot_curves

            out = Path(args.plots)
            out.mkdir(parents=True, exist_ok=True)
            se = est.set_index("product")["se"]
            for row in rec.itertuples():
                plot_curves(row, se[row.product], out / f"{row.product}.png")
            print(f"wrote {len(rec)} charts to {out}")

    elif args.command == "whatif":
        from .elasticity import estimate
        from .features import add_calendar, build
        from .forecast import MODELS
        from .whatif import implied_elasticity, scenario

        sales = _load(f"{args.data}/sales.csv")
        products = pd.read_csv(f"{args.data}/products.csv").set_index("product")
        feats = build(sales)
        cut = feats["date"].max() - pd.Timedelta(days=27)
        model = MODELS[args.model]().fit(feats[feats["date"] < cut])
        rows = feats[feats["date"] >= cut]
        print(scenario(model, rows, args.pct, products["unit_cost"]).round(0).to_string())
        reg = estimate(add_calendar(sales)).set_index("product")["elasticity"]
        cmp = pd.DataFrame({"true": products["true_elasticity"], "regression": reg,
                            f"{args.model}_implied": implied_elasticity(model, rows)})
        print("\nelasticity: truth vs Poisson regression vs the forecaster's implied response")
        print(cmp.round(2).to_string())
        print("MAE vs truth: " + ", ".join(f"{c} {(cmp[c] - cmp['true']).abs().mean():.3f}" for c in cmp.columns[1:]))

    elif args.command == "report":
        from .report import build_report

        md = build_report()
        if args.write:
            out = Path(__file__).resolve().parent.parent / "docs" / "results.md"
            out.parent.mkdir(exist_ok=True)
            out.write_text(md, encoding="utf-8")
            print(f"wrote {out}")
        print(md)
    return 0


if __name__ == "__main__":
    sys.exit(main())
