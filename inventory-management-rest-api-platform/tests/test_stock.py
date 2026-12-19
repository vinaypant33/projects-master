def level(api, pid=1, wid=1):
    items = api.get(f"/stock?product_id={pid}&warehouse_id={wid}").json["items"]
    return items[0] if items else {"on_hand": 0, "reserved": 0, "available": 0}


def test_receipt_transfer_adjust_and_ledger(stocked):
    t = stocked.post("/stock/transfers", json={"product_id": 1, "from_warehouse_id": 1, "to_warehouse_id": 2,
                                                "quantity": 4})
    assert t.status_code == 201 and t.json["from"]["on_hand"] == 6 and t.json["to"]["on_hand"] == 4
    assert stocked.post("/stock/adjustments", json={"product_id": 1, "warehouse_id": 2, "delta": -1,
                                                    "reason": "damage"}).status_code == 201
    ledger = stocked.get("/products/1/movements").json["items"]
    assert [m["kind"] for m in ledger] == ["adjustment", "transfer_in", "transfer_out", "receipt"]
    assert stocked.get("/stock/reconciliation").json == {"ok": True, "mismatches": []}


def test_cannot_go_negative(stocked):
    r = stocked.post("/stock/transfers", json={"product_id": 1, "from_warehouse_id": 1, "to_warehouse_id": 2,
                                                "quantity": 11})
    assert r.status_code == 409 and r.json["type"] == "insufficient_stock" and r.json["available"] == 10
    r = stocked.post("/stock/adjustments", json={"product_id": 2, "warehouse_id": 1, "delta": -1, "reason": "count"})
    assert r.status_code == 409
    assert level(stocked)["on_hand"] == 10


def test_order_reservation_is_all_or_nothing(stocked):
    stocked.post("/stock/receipts", json={"product_id": 2, "warehouse_id": 1, "quantity": 2})
    lines = [{"product_id": 1, "warehouse_id": 1, "quantity": 5}, {"product_id": 2, "warehouse_id": 1, "quantity": 3}]
    r = stocked.post("/orders/SO-1/reservations", json={"lines": lines}, role="clerk")
    assert r.status_code == 409 and r.json["lines"] == [{"product_id": 2, "warehouse_id": 1, "requested": 3,
                                                         "available": 2}]
    assert level(stocked)["reserved"] == 0  # line 1 was rolled back too


def test_reserve_fulfil_cancel(stocked):
    lines = [{"product_id": 1, "warehouse_id": 1, "quantity": 3}, {"product_id": 1, "warehouse_id": 1, "quantity": 2}]
    r = stocked.post("/orders/SO-2/reservations", json={"lines": lines}, role="clerk")
    assert r.status_code == 201 and r.json["lines"][0]["quantity"] == 5  # duplicate lines merged
    assert level(stocked) == {**level(stocked), "on_hand": 10, "reserved": 5, "available": 5}
    assert stocked.post("/orders/SO-2/reservations", json={"lines": lines}, role="clerk").status_code == 409
    # cannot adjust below what is reserved
    assert stocked.post("/stock/adjustments", json={"product_id": 1, "warehouse_id": 1, "delta": -6,
                                                    "reason": "count"}).status_code == 409
    assert stocked.post("/orders/SO-2/fulfil", role="clerk").json["status"] == "fulfilled"
    assert level(stocked)["on_hand"] == 5 and level(stocked)["reserved"] == 0
    stocked.post("/orders/SO-3/reservations", json={"lines": [lines[0]]}, role="clerk")
    assert stocked.post("/orders/SO-3/cancel", role="clerk").json["status"] == "released"
    assert level(stocked)["available"] == 5
    assert stocked.get("/stock/reconciliation").json["ok"]


def test_idempotent_receipt(stocked):
    key = {"Idempotency-Key": "po-778-line-1"}
    body = {"product_id": 1, "warehouse_id": 1, "quantity": 7, "reference": "PO-778"}
    first = stocked.post("/stock/receipts", json=body, headers=key)
    replay = stocked.post("/stock/receipts", json=body, headers=key)
    assert first.status_code == replay.status_code == 201
    assert replay.headers["Idempotent-Replay"] == "true" and replay.json == first.json
    assert level(stocked)["on_hand"] == 17
    assert stocked.post("/stock/receipts", json={**body, "quantity": 8}, headers=key).status_code == 422
    # keys are per user: the clerk can use the same key for their own request
    assert stocked.post("/stock/receipts", json=body, headers=key, role="clerk").status_code == 201
    assert level(stocked)["on_hand"] == 24
