"""Many clients at once against one database file.

Each thread uses its own test client, so every request runs in its own
request context with its own SQLite connection, as under a threaded server.
"""
import threading
from collections import Counter


def run_threads(n, target):
    threads = [threading.Thread(target=target, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()


def test_last_units_are_never_oversold(app, stocked):
    headers = stocked.login("clerk")
    results = []

    def buy(i):
        client = app.test_client()
        r = client.post(f"/api/v1/orders/WEB-{i}/reservations", headers=headers,
                        json={"lines": [{"product_id": 1, "warehouse_id": 1, "quantity": 1}]})
        results.append(r.status_code)

    run_threads(25, buy)
    assert Counter(results) == {201: 10, 409: 15}
    level = stocked.get("/stock?product_id=1&warehouse_id=1").json["items"][0]
    assert level["reserved"] == 10 and level["available"] == 0


def test_mixed_load_keeps_ledger_consistent(app, stocked):
    headers = stocked.login("manager")
    errors = []

    def worker(i):
        client = app.test_client()
        for k in range(15):
            if (i + k) % 3 == 0:
                r = client.post("/api/v1/stock/receipts", headers=headers,
                                json={"product_id": 1 + k % 2, "warehouse_id": 1 + i % 2, "quantity": 3})
            else:
                r = client.post("/api/v1/stock/transfers", headers=headers,
                                json={"product_id": 1 + k % 2, "from_warehouse_id": 1 + i % 2,
                                      "to_warehouse_id": 2 - i % 2, "quantity": 2})
            if r.status_code not in (201, 409):
                errors.append((r.status_code, r.json))

    run_threads(8, worker)
    assert errors == []
    assert stocked.get("/stock/reconciliation").json == {"ok": True, "mismatches": []}
    levels = stocked.get("/stock").json["items"]
    assert all(l["on_hand"] >= 0 and l["available"] >= 0 for l in levels)
