import re

from flask import Blueprint, request

from ..auth import current_user, require
from ..idempotency import idempotent
from ..db import get_db, transaction
from ..errors import ValidationFailed
from ..services import orders
from ..validation import Field, validate

bp = Blueprint("orders", __name__)

ORDER_REF = r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}"
LINE = {"product_id": Field(int, required=True, min=1), "warehouse_id": Field(int, required=True, min=1),
        "quantity": Field(int, required=True, min=1, max=100_000)}


def _lines(body) -> list:
    if not isinstance(body, dict) or not isinstance(body.get("lines"), list) or not body["lines"]:
        raise ValidationFailed("request body is invalid", errors={"lines": "must be a non-empty list"})
    if len(body["lines"]) > 200:
        raise ValidationFailed("request body is invalid", errors={"lines": "at most 200 lines"})
    out, errors = [], {}
    for i, line in enumerate(body["lines"]):
        try:
            out.append(validate(line, LINE))
        except ValidationFailed as e:
            for k, v in e.extra["errors"].items():
                errors[f"lines[{i}].{k}"] = v
    if errors:
        raise ValidationFailed("request body is invalid", errors=errors)
    return out


def _ref(order_ref: str) -> str:
    if not re.fullmatch(ORDER_REF, order_ref):
        raise ValidationFailed("invalid order reference", errors={"order_ref": f"must match {ORDER_REF}"})
    return order_ref


@bp.post("/orders/<order_ref>/reservations")
@require("stock:reserve")
@idempotent
def reserve(order_ref: str):
    lines = _lines(request.get_json(silent=True))
    with transaction() as conn:
        result = orders.reserve_order(conn, _ref(order_ref), lines, current_user()["id"])
    return result, 201


@bp.get("/orders/<order_ref>")
@require("stock:read")
def get_order(order_ref: str):
    return orders.order(get_db(), _ref(order_ref))


@bp.post("/orders/<order_ref>/fulfil")
@require("stock:reserve")
@idempotent
def fulfil(order_ref: str):
    with transaction() as conn:
        return orders.fulfil_order(conn, _ref(order_ref), current_user()["id"])


@bp.post("/orders/<order_ref>/cancel")
@require("stock:reserve")
@idempotent
def cancel(order_ref: str):
    with transaction() as conn:
        return orders.cancel_order(conn, _ref(order_ref))
