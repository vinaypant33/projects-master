from flask import Blueprint, request

from ..auth import current_user, require
from ..idempotency import idempotent
from ..db import get_db, rows, transaction
from ..errors import ValidationFailed
from ..services import stock
from ..validation import Field, query_int, validate

bp = Blueprint("stock", __name__)

ID = dict(type=int, required=True, min=1)
RECEIPT = {"product_id": Field(**ID), "warehouse_id": Field(**ID),
           "quantity": Field(int, required=True, min=1, max=1_000_000),
           "reference": Field(str, max_length=64, nullable=True)}
ADJUSTMENT = {"product_id": Field(**ID), "warehouse_id": Field(**ID),
              "delta": Field(int, required=True, min=-1_000_000, max=1_000_000),
              "reason": Field(str, required=True, choices=("count", "damage", "shrinkage", "found", "other"))}
TRANSFER = {"product_id": Field(**ID), "from_warehouse_id": Field(**ID), "to_warehouse_id": Field(**ID),
            "quantity": Field(int, required=True, min=1, max=1_000_000),
            "reference": Field(str, max_length=64, nullable=True)}


@bp.get("/stock")
@require("stock:read")
def levels():
    where, params = [], []
    for key in ("product_id", "warehouse_id"):
        if request.args.get(key):
            where.append(f"s.{key} = ?")
            params.append(query_int(request.args, key, 0, 1, 10**9))
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    items = rows(get_db().execute(
        f"""SELECT s.product_id, p.sku, s.warehouse_id, w.code AS warehouse, s.on_hand, s.reserved,
                   s.on_hand - s.reserved AS available
            FROM stock_levels s JOIN products p ON p.id = s.product_id JOIN warehouses w ON w.id = s.warehouse_id
            {clause} ORDER BY p.sku, w.code""", params))
    return {"items": items}


@bp.post("/stock/receipts")
@require("stock:receive")
@idempotent
def receive():
    d = validate(request.get_json(silent=True), RECEIPT)
    with transaction() as conn:
        result = stock.receive(conn, d["product_id"], d["warehouse_id"], d["quantity"], d.get("reference"),
                               current_user()["id"])
    return result, 201


@bp.post("/stock/adjustments")
@require("stock:adjust")
@idempotent
def adjust():
    d = validate(request.get_json(silent=True), ADJUSTMENT)
    if d["delta"] == 0:
        raise ValidationFailed("request body is invalid", errors={"delta": "must not be 0"})
    with transaction() as conn:
        result = stock.adjust(conn, d["product_id"], d["warehouse_id"], d["delta"], d["reason"], current_user()["id"])
    return result, 201


@bp.post("/stock/transfers")
@require("stock:transfer")
@idempotent
def transfer():
    d = validate(request.get_json(silent=True), TRANSFER)
    with transaction() as conn:
        result = stock.transfer(conn, d["product_id"], d["from_warehouse_id"], d["to_warehouse_id"], d["quantity"],
                                d.get("reference"), current_user()["id"])
    return result, 201


@bp.get("/products/<int:product_id>/movements")
@require("stock:read")
def movements(product_id: int):
    limit = query_int(request.args, "limit", 100, 1, 1000)
    wh = query_int(request.args, "warehouse_id", 0, 0, 10**9) or None
    return {"items": stock.ledger(get_db(), product_id, wh, limit)}


@bp.get("/stock/reconciliation")
@require("audit:read")
def reconciliation():
    mismatches = stock.reconcile(get_db())
    return {"ok": not mismatches, "mismatches": mismatches}
