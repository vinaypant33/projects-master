"""Integration events: a transactional outbox plus webhook delivery.

``emit()`` is called inside the same transaction as the stock change it
describes, so an event exists if and only if the change was committed - no
"stock moved but nobody was told" and no notifications for rolled-back work.
Delivery happens later (``deliver_due``), outside any request:

* the body is signed: ``X-Inventory-Signature: sha256=<hex HMAC of the body
  with the webhook's secret>``, so receivers can verify it came from us;
* non-2xx answers and network errors are retried with exponential backoff
  (30 s, 60 s, 120 s, ...) and marked ``failed`` after ``MAX_ATTEMPTS``.

Events: stock.changed, stock.low, order.reserved, order.fulfilled, order.cancelled
"""
import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request

from ..db import rows

EVENTS = ("stock.changed", "stock.low", "order.reserved", "order.fulfilled", "order.cancelled")
MAX_ATTEMPTS = 6
BASE_DELAY_S = 30


def emit(conn, event: str, payload: dict) -> int:
    body = json.dumps({"event": event, "data": payload}, sort_keys=True)
    outbox_id = conn.execute("INSERT INTO outbox (event, payload) VALUES (?, ?)", (event, body)).lastrowid
    for hook in conn.execute("SELECT id, events FROM webhooks WHERE active = 1"):
        wanted = {e.strip() for e in hook["events"].split(",")}
        if "*" in wanted or event in wanted:
            conn.execute("INSERT INTO deliveries (outbox_id, webhook_id) VALUES (?, ?)", (outbox_id, hook["id"]))
    return outbox_id


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def http_post(url: str, body: bytes, headers: dict, timeout: float = 5.0) -> int:
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", **headers},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code


def deliver_due(conn, send=http_post, now: float = None, limit: int = 100) -> dict:
    """Try every delivery that is due. Returns counts by outcome."""
    now = time.time() if now is None else now
    due = rows(conn.execute(
        """SELECT d.id, d.attempts, d.outbox_id, o.event, o.payload, w.url, w.secret
           FROM deliveries d JOIN outbox o ON o.id = d.outbox_id JOIN webhooks w ON w.id = d.webhook_id
           WHERE d.status = 'pending' AND d.next_attempt_at <= ? ORDER BY d.id LIMIT ?""", (now, limit)))
    counts = {"delivered": 0, "retry": 0, "failed": 0}
    for d in due:
        body = d["payload"].encode()
        headers = {"X-Inventory-Event": d["event"], "X-Inventory-Delivery": str(d["id"]),
                   "X-Inventory-Signature": sign(d["secret"], body)}
        try:
            status, error = send(d["url"], body, headers), None
        except Exception as e:  # network errors, timeouts
            status, error = None, f"{type(e).__name__}: {e}"
        attempts = d["attempts"] + 1
        if status is not None and 200 <= status < 300:
            conn.execute("""UPDATE deliveries SET status = 'delivered', attempts = ?, last_status = ?, last_error = NULL,
                            delivered_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ?""",
                         (attempts, status, d["id"]))
            counts["delivered"] += 1
        else:
            final = attempts >= MAX_ATTEMPTS
            conn.execute("""UPDATE deliveries SET status = ?, attempts = ?, last_status = ?, last_error = ?,
                            next_attempt_at = ? WHERE id = ?""",
                         ("failed" if final else "pending", attempts, status, error or f"HTTP {status}",
                          now + BASE_DELAY_S * 2 ** (attempts - 1), d["id"]))
            counts["failed" if final else "retry"] += 1
    return counts
