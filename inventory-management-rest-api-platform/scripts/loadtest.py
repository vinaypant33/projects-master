"""Load test over real HTTP: a threaded server on localhost and N client threads.

Phase 1 (reads):  GET /products?per_page=25 and GET /stock?product_id=..
Phase 2 (writes): every client tries to reserve 1 unit of the same product,
                  which has exactly --stock units. Exactly --stock requests
                  must succeed and the product must end at 0 available.

    python scripts/loadtest.py --clients 16 --requests 50
"""
import argparse
import json
import os
import statistics
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from werkzeug.serving import WSGIRequestHandler, make_server  # noqa: E402

from inventory.app import create_app  # noqa: E402
from inventory.db import get_db, transaction  # noqa: E402
from inventory.seed import seed  # noqa: E402
from inventory.services import stock  # noqa: E402


class QuietHandler(WSGIRequestHandler):
    def log_request(self, *args, **kwargs):
        pass


def call(base, method, path, token, body=None):
    req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status = r.status
            r.read()
    except urllib.error.HTTPError as e:
        status = e.code
    return status, (time.perf_counter() - started) * 1000


def run_phase(n_clients, work):
    results, threads = [], []
    lock = threading.Lock()

    def client(i):
        out = work(i)
        with lock:
            results.extend(out)

    started = time.perf_counter()
    for i in range(n_clients):
        t = threading.Thread(target=client, args=(i,))
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
    return results, time.perf_counter() - started


def summary(name, results, seconds):
    lat = sorted(ms for _, ms in results)
    statuses = {}
    for s, _ in results:
        statuses[s] = statuses.get(s, 0) + 1
    print(f"{name:<7} {len(results):>5} requests in {seconds:5.2f}s = {len(results) / seconds:7.1f} req/s   "
          f"p50 {statistics.median(lat):6.1f} ms  p95 {lat[int(len(lat) * 0.95) - 1]:6.1f} ms   statuses {statuses}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clients", type=int, default=16)
    ap.add_argument("--requests", type=int, default=50, help="read requests per client")
    ap.add_argument("--stock", type=int, default=100)
    ap.add_argument("--port", type=int, default=5099)
    args = ap.parse_args()

    db = os.path.join(tempfile.mkdtemp(), "load.db")
    app = create_app({"DATABASE": db})
    with app.app_context():
        seed(get_db(), n_products=100, n_orders=0)
        with transaction() as conn:
            conn.execute("INSERT INTO products (sku, name, category, unit_cost, unit_price) "
                         "VALUES ('HOT-ITEM', 'Hot item', 'tools', 10, 15)")
            hot = conn.execute("SELECT id FROM products WHERE sku = 'HOT-ITEM'").fetchone()[0]
            stock.receive(conn, hot, 1, args.stock)
    server = make_server("127.0.0.1", args.port, app, threaded=True, request_handler=QuietHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{args.port}/api/v1"

    login = urllib.request.Request(base + "/auth/token", method="POST",
                                   data=json.dumps({"email": "clerk@example.com", "password": "clerk-demo-pass"}).encode(),
                                   headers={"Content-Type": "application/json"})
    token = json.load(urllib.request.urlopen(login))["access_token"]

    def reads(i):
        out = []
        for k in range(args.requests):
            path = "/products?per_page=25&page=%d" % (1 + k % 4) if k % 2 else "/stock?product_id=%d" % (1 + (i * k) % 100)
            out.append(call(base, "GET", path, token))
        return out

    def writes(i):
        out = []
        per_client = -(-(args.stock * 2) // args.clients)  # twice as many attempts as units
        for k in range(per_client):
            out.append(call(base, "POST", f"/orders/LT-{i}-{k}/reservations", token,
                            {"lines": [{"product_id": hot, "warehouse_id": 1, "quantity": 1}]}))
        return out

    print(f"{args.clients} clients against a threaded server on {base}")
    summary("reads", *run_phase(args.clients, reads))
    results, seconds = run_phase(args.clients, writes)
    summary("reserve", results, seconds)
    ok = sum(1 for s, _ in results if s == 201)
    with app.app_context():
        level = stock.level(get_db(), hot, 1)
        drift = stock.reconcile(get_db())
    print(f"reservations accepted: {ok} of {len(results)} (stock was {args.stock}); "
          f"available now {level['available']}; ledger mismatches: {len(drift)}")
    server.shutdown()
    sys.exit(0 if ok == args.stock and level["available"] == 0 and not drift else 1)


if __name__ == "__main__":
    main()
