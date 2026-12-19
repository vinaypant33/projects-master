"""Command line: python -m churnlens {build,sql,report,all}."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .db import build, connect, query_names, run_query


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="churnlens", description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="simulate customers and load them into SQLite")
    b.add_argument("--db", default="churn.db")
    b.add_argument("--customers", type=int, default=4000)
    b.add_argument("--months", type=int, default=24)
    b.add_argument("--seed", type=int, default=11)

    q = sub.add_parser("sql", help="run one of the queries in sql/queries")
    q.add_argument("name", choices=query_names())
    q.add_argument("--db", default="churn.db")

    for name in ("report", "all"):
        r = sub.add_parser(name, help="write the HTML report and the target list"
                           if name == "report" else "build the database, then write the report")
        r.add_argument("--db", default="churn.db")
        r.add_argument("--out", default="out")
        r.add_argument("--targets", type=int, default=200, help="size of the call list")
        if name == "all":
            r.add_argument("--customers", type=int, default=4000)
            r.add_argument("--seed", type=int, default=11)

    args = parser.parse_args(argv)

    if args.cmd in ("build", "all"):
        Path(args.db).unlink(missing_ok=True)
        conn = build(args.db, n_customers=args.customers, seed=args.seed,
                     **({"months": args.months} if args.cmd == "build" else {}))
        n = conn.execute("SELECT COUNT(*) FROM customers").fetchone()[0]
        print(f"built {args.db}: {n:,} customers")
        if args.cmd == "build":
            return 0
    else:
        if not Path(args.db).exists():
            parser.error(f"{args.db} does not exist; run `python -m churnlens build` first")
        conn = connect(args.db)

    if args.cmd == "sql":
        print(run_query(conn, args.name).to_string(index=False))
        return 0

    from .analysis import run
    from .insights import findings
    from .report import render

    results = run(conn, top_targets=args.targets)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "retention_report.html").write_text(render(results), encoding="utf-8")
    results["targets"].to_csv(out / "retention_targets.csv", index=False)
    results["priorities"].to_csv(out / "segment_priorities.csv", index=False)
    for line in findings(results):
        print("-", line)
    print(f"wrote {out / 'retention_report.html'}, retention_targets.csv, segment_priorities.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
