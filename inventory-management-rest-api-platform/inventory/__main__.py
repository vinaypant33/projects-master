"""Command line.

    python -m inventory seed                  # create the database and demo data
    python -m inventory run --port 5000       # development server
    python -m inventory dispatch --loop       # deliver webhooks every few seconds
    python -m inventory openapi               # write docs/openapi.json
    python -m inventory reconcile             # check stock levels against the ledger
"""
import argparse
import json
import time

from .app import create_app
from .db import get_db, transaction


def main(argv=None):
    ap = argparse.ArgumentParser(prog="inventory", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", help="database file (default: instance/inventory.db or $INVENTORY_DB)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("seed")
    s.add_argument("--products", type=int, default=120)
    s.add_argument("--orders", type=int, default=300)
    r = sub.add_parser("run")
    r.add_argument("--host", default="127.0.0.1")
    r.add_argument("--port", type=int, default=5000)
    d = sub.add_parser("dispatch")
    d.add_argument("--loop", action="store_true")
    d.add_argument("--interval", type=float, default=5.0)
    o = sub.add_parser("openapi")
    o.add_argument("--out", default="docs/openapi.json")
    sub.add_parser("reconcile")
    args = ap.parse_args(argv)

    app = create_app({"DATABASE": args.db} if args.db else None)
    with app.app_context():
        if args.cmd == "seed":
            from .seed import seed
            print(seed(get_db(), args.products, args.orders))
        elif args.cmd == "run":
            app.run(host=args.host, port=args.port, threaded=True)
        elif args.cmd == "dispatch":
            from .services.events import deliver_due
            while True:
                with transaction() as conn:
                    print(deliver_due(conn), flush=True)
                if not args.loop:
                    break
                time.sleep(args.interval)
        elif args.cmd == "openapi":
            from .openapi import build_spec
            with open(args.out, "w", encoding="utf-8") as f:
                json.dump(build_spec(app), f, indent=2)
            print(f"wrote {args.out}")
        elif args.cmd == "reconcile":
            from .services.stock import reconcile
            mismatches = reconcile(get_db())
            print("ledger and stock levels agree" if not mismatches else mismatches)


if __name__ == "__main__":
    main()
