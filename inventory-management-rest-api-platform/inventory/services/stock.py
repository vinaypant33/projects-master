"""Stock operations. Every function here must be called inside
``db.transaction()`` (BEGIN IMMEDIATE), and each one:

1. reads the current level under the write lock,
2. checks the business rule (enough available stock, active product ...),
3. writes the new level *and* a ledger row in the same transaction.

So the stock level always equals the sum of the ledger, and two concurrent
requests cannot both take the last unit. The CHECK constraints in the schema
(on_hand >= 0, reserved <= on_hand) are a second line of defence.

available = on_hand - reserved
"""
from ..db import row, rows
from ..errors import Conflict, InsufficientStock, NotFound
from . import events


def _active_product(conn, product_id: int, must_be_active: bool = True) -> dict:
    p = row(conn.execute("SELECT id, sku, active FROM products WHERE id = ?", (product_id,)).fetchone())
    if p is None:
        raise NotFound(f"product {product_id} not found")
    if must_be_active and not p["active"]:
        raise Conflict(f"product {p['sku']} is inactive")
    return p


def _warehouse(conn, warehouse_id: int) -> dict:
    w = row(conn.execute("SELECT id, code, active FROM warehouses WHERE id = ?", (warehouse_id,)).fetchone())
    if w is None:
        raise NotFound(f"warehouse {warehouse_id} not found")
    if not w["active"]:
        raise Conflict(f"warehouse {w['code']} is inactive")
    return w


def level(conn, product_id: int, warehouse_id: int) -> dict:
    r = row(conn.execute("SELECT on_hand, reserved FROM stock_levels WHERE product_id = ? AND warehouse_id = ?",
                         (product_id, warehouse_id)).fetchone())
    r = r or {"on_hand": 0, "reserved": 0}
    return {"product_id": product_id, "warehouse_id": warehouse_id, **r, "available": r["on_hand"] - r["reserved"]}


def notify_level(conn, product_id: int, warehouse_id: int, available_before: int, cause: str) -> None:
    """Emit stock.changed, and stock.low when available stock crosses the reorder level."""
    now = level(conn, product_id, warehouse_id)
    p = conn.execute("SELECT sku, reorder_level FROM products WHERE id = ?", (product_id,)).fetchone()
    events.emit(conn, "stock.changed", {**now, "sku": p["sku"], "cause": cause})
    if now["available"] <= p["reorder_level"] < available_before:
        events.emit(conn, "stock.low", {**now, "sku": p["sku"], "reorder_level": p["reorder_level"]})


def _change(conn, product_id, warehouse_id, delta, kind, reference, reason, user_id) -> int:
    before = level(conn, product_id, warehouse_id)["available"]
    # Not an upsert: SQLite checks CHECK constraints on the row an
    # INSERT ... ON CONFLICT *would* insert, so a negative delta written that
    # way fails even when the existing row has enough stock.
    cur = conn.execute("UPDATE stock_levels SET on_hand = on_hand + ? WHERE product_id = ? AND warehouse_id = ?",
                       (delta, product_id, warehouse_id))
    if cur.rowcount == 0:
        if delta < 0:
            raise InsufficientStock(f"no stock of product {product_id} in warehouse {warehouse_id}",
                                    **level(conn, product_id, warehouse_id))
        conn.execute("INSERT INTO stock_levels (product_id, warehouse_id, on_hand) VALUES (?, ?, ?)",
                     (product_id, warehouse_id, delta))
    movement = conn.execute("""INSERT INTO stock_movements (product_id, warehouse_id, kind, quantity, reference, reason,
                               user_id) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                            (product_id, warehouse_id, kind, delta, reference, reason, user_id)).lastrowid
    notify_level(conn, product_id, warehouse_id, before, kind)
    return movement


def receive(conn, product_id, warehouse_id, quantity, reference=None, user_id=None) -> dict:
    """Goods in (purchase order receipt, customer return)."""
    _active_product(conn, product_id)
    _warehouse(conn, warehouse_id)
    movement = _change(conn, product_id, warehouse_id, quantity, "receipt", reference, None, user_id)
    return {"movement_id": movement, **level(conn, product_id, warehouse_id)}


def adjust(conn, product_id, warehouse_id, delta, reason, user_id=None) -> dict:
    """Stock count correction (damage, shrinkage, found stock). Cannot take
    on_hand below what is already reserved."""
    _active_product(conn, product_id, must_be_active=delta > 0)  # stock of inactive items can be written off
    _warehouse(conn, warehouse_id)
    current = level(conn, product_id, warehouse_id)
    if current["on_hand"] + delta < current["reserved"]:
        raise InsufficientStock(f"adjustment would leave on_hand {current['on_hand'] + delta} below reserved "
                                f"{current['reserved']}", **current)
    movement = _change(conn, product_id, warehouse_id, delta, "adjustment", None, reason, user_id)
    return {"movement_id": movement, **level(conn, product_id, warehouse_id)}


def transfer(conn, product_id, from_wh, to_wh, quantity, reference=None, user_id=None) -> dict:
    if from_wh == to_wh:
        raise Conflict("source and destination warehouse are the same")
    _active_product(conn, product_id)
    _warehouse(conn, from_wh)
    _warehouse(conn, to_wh)
    source = level(conn, product_id, from_wh)
    if source["available"] < quantity:
        raise InsufficientStock(f"only {source['available']} available in warehouse {from_wh}", **source)
    out_id = _change(conn, product_id, from_wh, -quantity, "transfer_out", reference, None, user_id)
    in_id = _change(conn, product_id, to_wh, quantity, "transfer_in", reference, None, user_id)
    return {"movements": [out_id, in_id], "from": level(conn, product_id, from_wh),
            "to": level(conn, product_id, to_wh)}


def ledger(conn, product_id: int, warehouse_id: int = None, limit: int = 100) -> list:
    sql = "SELECT * FROM stock_movements WHERE product_id = ?"
    params = [product_id]
    if warehouse_id:
        sql += " AND warehouse_id = ?"
        params.append(warehouse_id)
    return rows(conn.execute(sql + " ORDER BY id DESC LIMIT ?", params + [limit]))


def reconcile(conn) -> list:
    """Stock levels that do not equal the sum of their ledger (should be none)."""
    return rows(conn.execute(
        """SELECT s.product_id, s.warehouse_id, s.on_hand, COALESCE(SUM(m.quantity), 0) AS ledger
           FROM stock_levels s LEFT JOIN stock_movements m
             ON m.product_id = s.product_id AND m.warehouse_id = s.warehouse_id
           GROUP BY s.product_id, s.warehouse_id HAVING s.on_hand != ledger"""))
