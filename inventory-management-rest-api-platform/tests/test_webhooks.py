import hashlib
import hmac
import json

from inventory.db import get_db, transaction
from inventory.services import events


class FakeReceiver:
    def __init__(self, statuses=None):
        self.calls, self.statuses = [], list(statuses or [])

    def __call__(self, url, body, headers):
        self.calls.append((url, body, headers))
        return self.statuses.pop(0) if self.statuses else 200


def deliver(app, send, now=None):
    with app.app_context():
        with transaction() as conn:
            return events.deliver_due(conn, send=send, now=now)


def test_events_are_signed_and_delivered(app, stocked):
    hook = stocked.post("/webhooks", json={"url": "https://erp.example.com/hooks", "events": "stock.changed,stock.low"})
    assert hook.status_code == 201
    secret = hook.json["secret"]
    stocked.post("/stock/transfers", json={"product_id": 1, "from_warehouse_id": 1, "to_warehouse_id": 2,
                                           "quantity": 6})  # 10 -> 4 available, reorder level 5
    receiver = FakeReceiver()
    assert deliver(app, receiver) == {"delivered": 3, "retry": 0, "failed": 0}
    kinds = [h["X-Inventory-Event"] for _, _, h in receiver.calls]
    assert sorted(kinds) == ["stock.changed", "stock.changed", "stock.low"]
    for _, body, headers in receiver.calls:
        expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        assert headers["X-Inventory-Signature"] == expected
    low = next(json.loads(b) for _, b, h in receiver.calls if h["X-Inventory-Event"] == "stock.low")
    assert low["data"]["available"] == 4 and low["data"]["reorder_level"] == 5


def test_failed_deliveries_back_off_then_give_up(app, stocked):
    stocked.post("/webhooks", json={"url": "https://down.example.com", "events": "order.reserved"})
    stocked.post("/orders/A-1/reservations", role="clerk", json={"lines": [{"product_id": 1, "warehouse_id": 1,
                                                                            "quantity": 1}]})
    receiver = FakeReceiver(statuses=[500] * 10)
    now = 1_000_000.0
    assert deliver(app, receiver, now)["retry"] == 1
    assert deliver(app, receiver, now + 10)["retry"] == 0  # not due yet (30 s backoff)
    for attempt in range(2, events.MAX_ATTEMPTS + 1):
        now += events.BASE_DELAY_S * 2 ** (attempt - 1)
        deliver(app, receiver, now)
    assert len(receiver.calls) == events.MAX_ATTEMPTS
    hist = stocked.get("/webhooks/1/deliveries").json["items"][0]
    assert hist["status"] == "failed" and hist["attempts"] == events.MAX_ATTEMPTS and hist["last_status"] == 500


def test_rolled_back_changes_emit_nothing(app, stocked):
    stocked.post("/webhooks", json={"url": "https://x.example.com", "events": "*"})
    with app.app_context():
        before = get_db().execute("SELECT COUNT(*) FROM outbox").fetchone()[0]
    r = stocked.post("/orders/B-1/reservations", role="clerk",
                     json={"lines": [{"product_id": 1, "warehouse_id": 1, "quantity": 2},
                                     {"product_id": 2, "warehouse_id": 1, "quantity": 1}]})
    assert r.status_code == 409
    with app.app_context():
        assert get_db().execute("SELECT COUNT(*) FROM outbox").fetchone()[0] == before


def test_unknown_event_rejected(stocked):
    r = stocked.post("/webhooks", json={"url": "https://x.example.com", "events": "stock.exploded"})
    assert r.status_code == 422
    assert stocked.get("/webhooks", role="clerk").status_code == 403
