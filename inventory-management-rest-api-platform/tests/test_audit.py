def test_writes_are_audited_with_request_id(stocked):
    r = stocked.post("/stock/transfers", role="manager", headers={"X-Request-ID": "ticket-4711-abc"},
                     json={"product_id": 1, "from_warehouse_id": 1, "to_warehouse_id": 2, "quantity": 99})
    assert r.status_code == 409 and r.headers["X-Request-ID"] == "ticket-4711-abc"
    stocked.post("/products", role="viewer", json={})
    log = stocked.get("/audit").json["items"]
    assert log[1]["request_id"] == "ticket-4711-abc" and log[1]["status"] == 409
    assert log[1]["email"] == "manager@example.com"
    assert log[0]["status"] == 403 and log[0]["email"] == "viewer@example.com"
    assert all(e["method"] != "GET" for e in log)
    assert stocked.get("/audit?status=403").json["items"] == [log[0]]


def test_generated_request_id_and_access(stocked):
    r = stocked.get("/products", role="viewer", headers={"X-Request-ID": "bad id!"})
    assert len(r.headers["X-Request-ID"]) == 32
    assert stocked.get("/audit", role="clerk").status_code == 403
