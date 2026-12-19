import re

from flask import Blueprint, request, url_for

from ..auth import require
from ..db import get_db, transaction
from ..errors import PreconditionFailed, PreconditionRequired
from ..services import catalog
from ..validation import Field, query_int, validate

bp = Blueprint("catalog", __name__)

SKU = r"[A-Z0-9][A-Z0-9-]{2,31}"
PRODUCT = {
    "sku": Field(str, required=True, pattern=SKU, transform=str.upper),
    "name": Field(str, required=True, max_length=120),
    "category": Field(str, required=True, max_length=60),
    "unit_cost": Field(float, required=True, min=0, max=1_000_000),
    "unit_price": Field(float, required=True, min=0, max=1_000_000),
    "reorder_level": Field(int, default=0, min=0, max=1_000_000),
    "active": Field(bool, default=True),
}
PRODUCT_PATCH = {k: Field(**{**v.__dict__, "required": False}) for k, v in PRODUCT.items() if k != "sku"}
WAREHOUSE = {
    "code": Field(str, required=True, pattern=r"[A-Z0-9-]{2,12}", transform=str.upper),
    "name": Field(str, required=True, max_length=100),
    "city": Field(str, max_length=100, nullable=True),
}


def etag(product: dict) -> str:
    return f'"v{product["version"]}"'


def if_match_version() -> int:
    header = request.headers.get("If-Match")
    if not header:
        raise PreconditionRequired("send If-Match with the ETag from GET /products/<id>")
    m = re.fullmatch(r'(?:W/)?"v(\d+)"', header.strip())
    if not m:
        raise PreconditionFailed(f"If-Match {header!r} is not an ETag of this API")
    return int(m.group(1))


def with_etag(product: dict, status: int = 200, headers: dict = None):
    return product, status, {"ETag": etag(product), **(headers or {})}


def page_response(endpoint: str, items: list, total: int, page: int, per_page: int, **args):
    pages = max(1, -(-total // per_page))
    body = {"items": items, "page": page, "per_page": per_page, "total": total, "pages": pages,
            "next": url_for(endpoint, page=page + 1, per_page=per_page, **args) if page < pages else None,
            "prev": url_for(endpoint, page=page - 1, per_page=per_page, **args) if page > 1 else None}
    return body


@bp.get("/products")
@require("products:read")
def list_products():
    a = request.args
    page, per_page = query_int(a, "page", 1, 1, 100_000), query_int(a, "per_page", 25, 1, 200)
    active = {"true": True, "false": False}.get(a.get("active", "").lower())
    filters = {k: a[k] for k in ("q", "category", "sort") if a.get(k)}
    if a.get("active"):
        filters["active"] = a["active"]
    items, total = catalog.list_products(get_db(), page, per_page, a.get("q"), a.get("category"), active,
                                         a.get("sort", "sku"))
    return page_response("catalog.list_products", items, total, page, per_page, **filters)


@bp.post("/products")
@require("products:write")
def create_product():
    data = validate(request.get_json(silent=True), PRODUCT)
    with transaction() as conn:
        pid = catalog.create_product(conn, data)
    return with_etag(catalog.get_product(get_db(), pid), 201,
                     {"Location": url_for("catalog.get_product", product_id=pid)})


@bp.get("/products/<int:product_id>")
@require("products:read")
def get_product(product_id: int):
    return with_etag(catalog.get_product(get_db(), product_id))


@bp.patch("/products/<int:product_id>")
@require("products:write")
def update_product(product_id: int):
    data = validate(request.get_json(silent=True), PRODUCT_PATCH, partial=True)
    version = if_match_version()
    with transaction() as conn:
        catalog.update_product(conn, product_id, data, expected_version=version)
    return with_etag(catalog.get_product(get_db(), product_id))


@bp.delete("/products/<int:product_id>")
@require("products:write")
def deactivate_product(product_id: int):
    """Products are never hard-deleted: the stock ledger refers to them."""
    version = if_match_version()
    with transaction() as conn:
        catalog.update_product(conn, product_id, {"active": 0}, expected_version=version)
    return "", 204


@bp.get("/warehouses")
@require("warehouses:read")
def list_warehouses():
    return {"items": catalog.list_warehouses(get_db())}


@bp.post("/warehouses")
@require("warehouses:write")
def create_warehouse():
    data = validate(request.get_json(silent=True), WAREHOUSE)
    with transaction() as conn:
        wid = catalog.create_warehouse(conn, data)
    return catalog.get_warehouse(get_db(), wid), 201
