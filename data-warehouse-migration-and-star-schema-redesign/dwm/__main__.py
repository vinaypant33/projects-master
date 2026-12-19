"""Command line: python -m dwm {seed,audit,build,test,lineage,all} [--db warehouse.db]"""
import argparse
import sqlite3
import sys
from pathlib import Path

from .audit import audit, to_markdown
from .checks import run_checks
from .runner import build, lineage_mermaid, load_models
from .seed import seed

DOCS = Path(__file__).resolve().parent.parent / "docs"


def cmd_seed(conn, _):
    seed(conn)
    print("seeded legacy tables")


def cmd_audit(conn, args):
    md = to_markdown(audit(conn))
    if args.write:
        DOCS.mkdir(exist_ok=True)
        (DOCS / "legacy_audit.md").write_text(md, encoding="utf-8")
        print(f"wrote {DOCS / 'legacy_audit.md'}")
    else:
        print(md)


def cmd_build(conn, _):
    for name, rows in build(conn):
        print(f"  built {name:<15} {rows:>7} rows")


def cmd_test(conn, _):
    failed = 0
    for name, failures in run_checks(conn):
        print(f"  {'PASS' if failures == 0 else 'FAIL'}  {name}" + (f"  ({failures})" if failures else ""))
        failed += failures > 0
    print(f"{failed} failed")
    return 1 if failed else 0


def cmd_lineage(_, __):
    print(lineage_mermaid(load_models()))


def main(argv=None):
    p = argparse.ArgumentParser(prog="dwm", description=__doc__)
    p.add_argument("command", choices=["seed", "audit", "build", "test", "lineage", "all"])
    p.add_argument("--db", default="warehouse.db")
    p.add_argument("--write", action="store_true", help="audit: write docs/legacy_audit.md")
    args = p.parse_args(argv)

    with sqlite3.connect(args.db) as conn:
        if args.command == "all":
            cmd_seed(conn, args)
            cmd_build(conn, args)
            return cmd_test(conn, args)
        return {"seed": cmd_seed, "audit": cmd_audit, "build": cmd_build,
                "test": cmd_test, "lineage": cmd_lineage}[args.command](conn, args) or 0


if __name__ == "__main__":
    sys.exit(main())
