import csv
import io
import re

from flask import Blueprint, Response, request

from ..auth import require
from ..db import get_db
from ..errors import ValidationFailed
from ..services import catalog, reports

bp = Blueprint("reports", __name__)


def tabular(items: list, filename: str):
    """JSON by default; ``?format=csv`` (or Accept: text/csv) for spreadsheets and BI imports."""
    wants_csv = request.args.get("format") == "csv" or request.accept_mimetypes.best == "text/csv"
    if not wants_csv:
        return {"items": items}
    buf = io.StringIO()
    if items:
        writer = csv.DictWriter(buf, fieldnames=list(items[0]))
        writer.writeheader()
        writer.writerows(items)
    return Response(buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{filename}.csv"'})


def _date(name: str):
    value = request.args.get(name)
    if value and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValidationFailed(f"{name} must be YYYY-MM-DD", errors={name: "must be YYYY-MM-DD"})
    return value


@bp.get("/reports/low-stock")
@require("reports:read")
def low_stock():
    return tabular(reports.low_stock(get_db()), "low_stock")


@bp.get("/reports/valuation")
@require("reports:read")
def valuation():
    by = request.args.get("by", "warehouse")
    if by not in ("warehouse", "category"):
        raise ValidationFailed("by must be warehouse or category", errors={"by": "must be warehouse or category"})
    return tabular(reports.valuation(get_db(), by), f"valuation_by_{by}")


@bp.get("/reports/movements")
@require("reports:read")
def movements():
    return tabular(reports.movement_summary(get_db(), _date("from"), _date("to")), "movements")


@bp.get("/exports/products")
@require("reports:read")
def export_products():
    items, _ = catalog.list_products(get_db(), 1, 1_000_000)
    return tabular(items, "products")
