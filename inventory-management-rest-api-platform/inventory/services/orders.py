"""Reservations for customer orders.

An order reserves stock for all its lines at once or not at all: every line
is checked and reserved inside one transaction, and if any line is short the
whole order is rolled back and the response lists every short line. Reserved
stock is no longer *available* but still *on hand* until the order is
fulfilled (shipped), which writes a ``fulfilment`` ledger row; cancelling
releases it.
"""
from ..db import row, rows
from ..errors import Conflict, InsufficientStock, NotFound
from . import events, stock


def reserve_order(conn, order_ref: str, lines: list, user_id=None) -> dict:
    if conn.execute("SELECT 1 FROM reservations WHERE order_ref = ? AND status = 'active'", (order_ref,)).fetchone():
        raise Conflict(f"order {order_ref} already has active reservations")
    # merge duplicate lines so two lines for the same item are checked together
    wanted = {}
    for line in lines:
        key = (line["product_id"], line["warehouse_id"])
        wanted[key] = wanted.get(key, 0) + line["quantity"]
    short = []
    for (pid, wid), qty in wanted.items():
        stock._active_product(conn, pid)
        stock._warehouse(conn, wid)
        current = stock.level(conn, pid, wid)
        if current["available"] < qty:
            short.append({"product_id": pid, "warehouse_id": wid, "requested": qty, "available": current["available"]})
    if short:
        raise InsufficientStock(f"{len(short)} line(s) cannot be reserved", lines=short)
    for (pid, wid), qty in wanted.items():
        before = stock.level(conn, pid, wid)["available"]
        conn.execute("UPDATE stock_levels SET reserved = reserved + ? WHERE product_id = ? AND warehouse_id = ?",
                     (qty, pid, wid))
        conn.execute("""INSERT INTO reservations (product_id, warehouse_id, quantity, order_ref, user_id)
                        VALUES (?, ?, ?, ?, ?)""", (pid, wid, qty, order_ref, user_id))
        stock.notify_level(conn, pid, wid, before, "reservation")
    result = order(conn, order_ref)
    events.emit(conn, "order.reserved", result)
    return result


def order(conn, order_ref: str) -> dict:
    lines = rows(conn.execute("""SELECT r.id, r.product_id, p.sku, r.warehouse_id, w.code AS warehouse, r.quantity,
                                        r.status, r.created_at, r.closed_at
                                 FROM reservations r JOIN products p ON p.id = r.product_id
                                 JOIN warehouses w ON w.id = r.warehouse_id
                                 WHERE r.order_ref = ? ORDER BY r.id""", (order_ref,)))
    if not lines:
        raise NotFound(f"order {order_ref} has no reservations")
    statuses = {l["status"] for l in lines if l["status"] != "released"} or {"released"}
    return {"order_ref": order_ref, "status": statuses.pop() if len(statuses) == 1 else "mixed", "lines": lines}


def _active_lines(conn, order_ref: str) -> list:
    lines = rows(conn.execute("SELECT * FROM reservations WHERE order_ref = ? AND status = 'active'", (order_ref,)))
    if not lines:
        if conn.execute("SELECT 1 FROM reservations WHERE order_ref = ?", (order_ref,)).fetchone():
            raise Conflict(f"order {order_ref} has no active reservations")
        raise NotFound(f"order {order_ref} has no reservations")
    return lines


def fulfil_order(conn, order_ref: str, user_id=None) -> dict:
    for r in _active_lines(conn, order_ref):
        conn.execute("UPDATE stock_levels SET reserved = reserved - ? WHERE product_id = ? AND warehouse_id = ?",
                     (r["quantity"], r["product_id"], r["warehouse_id"]))
        stock._change(conn, r["product_id"], r["warehouse_id"], -r["quantity"], "fulfilment", order_ref, None, user_id)
        conn.execute("""UPDATE reservations SET status = 'fulfilled',
                        closed_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ?""", (r["id"],))
    result = order(conn, order_ref)
    events.emit(conn, "order.fulfilled", result)
    return result


def cancel_order(conn, order_ref: str) -> dict:
    for r in _active_lines(conn, order_ref):
        before = stock.level(conn, r["product_id"], r["warehouse_id"])["available"]
        conn.execute("UPDATE stock_levels SET reserved = reserved - ? WHERE product_id = ? AND warehouse_id = ?",
                     (r["quantity"], r["product_id"], r["warehouse_id"]))
        conn.execute("""UPDATE reservations SET status = 'released',
                        closed_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now') WHERE id = ?""", (r["id"],))
        stock.notify_level(conn, r["product_id"], r["warehouse_id"], before, "release")
    result = order(conn, order_ref)
    events.emit(conn, "order.cancelled", result)
    return result
