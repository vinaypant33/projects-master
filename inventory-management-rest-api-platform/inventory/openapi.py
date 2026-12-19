"""OpenAPI 3 document built from the registered routes and the validation
schemas, so the spec cannot drift from what the code accepts.

Served at ``/openapi.json``; ``python -m inventory openapi`` writes it to
``docs/openapi.json``.
"""
import re

from flask import Blueprint, current_app

from .api import auth as auth_api, catalog, orders, stock, webhooks
from .validation import MISSING

bp = Blueprint("openapi", __name__)

REQUEST_BODIES = {
    "auth.token": auth_api.LOGIN, "auth.create_user": auth_api.NEW_USER, "auth.update_user": auth_api.UPDATE_USER,
    "catalog.create_product": catalog.PRODUCT, "catalog.update_product": catalog.PRODUCT_PATCH,
    "catalog.create_warehouse": catalog.WAREHOUSE,
    "stock.receive": stock.RECEIPT, "stock.adjust": stock.ADJUSTMENT, "stock.transfer": stock.TRANSFER,
    "webhooks.create_hook": webhooks.WEBHOOK,
}
TYPES = {int: "integer", float: "number", str: "string", bool: "boolean"}
IDEMPOTENT = {"stock.receive", "stock.adjust", "stock.transfer", "orders.reserve", "orders.fulfil", "orders.cancel"}
CONDITIONAL = {"catalog.update_product", "catalog.deactivate_product"}


def field_schema(f) -> dict:
    s = {"type": TYPES[f.type]}
    for attr, key in (("min", "minimum"), ("max", "maximum"), ("min_length", "minLength"),
                      ("max_length", "maxLength"), ("pattern", "pattern")):
        if getattr(f, attr) is not None:
            s[key] = getattr(f, attr)
    if f.choices:
        s["enum"] = list(f.choices)
    if f.nullable:
        s["nullable"] = True
    if f.default is not MISSING and f.default is not None:
        s["default"] = f.default
    return s


def object_schema(fields: dict) -> dict:
    return {"type": "object", "additionalProperties": False,
            "properties": {k: field_schema(f) for k, f in fields.items()},
            "required": [k for k, f in fields.items() if f.required]}


def build_spec(app) -> dict:
    paths = {}
    for rule in sorted(app.url_map.iter_rules(), key=lambda r: r.rule):
        if rule.endpoint in ("static", "openapi.spec"):
            continue
        view = app.view_functions[rule.endpoint]
        path = re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", rule.rule)
        for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
            op = {"operationId": rule.endpoint.replace(".", "_"),
                  "summary": (view.__doc__ or rule.endpoint.split(".")[-1].replace("_", " ")).strip().splitlines()[0],
                  "responses": {"200": {"description": "OK"}, "4XX": {"$ref": "#/components/responses/Problem"}}}
            params = [{"name": n, "in": "path", "required": True,
                       "schema": {"type": "integer" if conv == "int" else "string"}}
                      for conv, n in re.findall(r"<(?:(\w+):)?(\w+)>", rule.rule)]
            if rule.endpoint in IDEMPOTENT:
                params.append({"name": "Idempotency-Key", "in": "header", "schema": {"type": "string", "maxLength": 100}})
            if rule.endpoint in CONDITIONAL:
                params.append({"name": "If-Match", "in": "header", "required": True, "schema": {"type": "string"}})
            if params:
                op["parameters"] = params
            permission = getattr(view, "permission", None)
            if permission:
                op["security"] = [{"bearer": []}]
                op["x-permission"] = permission
            if rule.endpoint in REQUEST_BODIES:
                op["requestBody"] = {"required": True, "content": {"application/json": {
                    "schema": object_schema(REQUEST_BODIES[rule.endpoint])}}}
            if rule.endpoint == "orders.reserve":
                line = object_schema(orders.LINE)
                op["requestBody"] = {"required": True, "content": {"application/json": {"schema": {
                    "type": "object", "required": ["lines"],
                    "properties": {"lines": {"type": "array", "minItems": 1, "maxItems": 200, "items": line}}}}}}
            paths.setdefault(path, {})[method.lower()] = op
    return {
        "openapi": "3.0.3",
        "info": {"title": "Inventory Management API", "version": "1.0.0",
                 "description": "Products, warehouses, transaction-safe stock movements, order reservations, "
                                "reports and webhooks. Errors are application/problem+json."},
        "servers": [{"url": "/"}],
        "paths": paths,
        "components": {
            "securitySchemes": {"bearer": {"type": "http", "scheme": "bearer",
                                           "description": "POST /api/v1/auth/token"}},
            "responses": {"Problem": {"description": "RFC 7807 problem", "content": {"application/problem+json": {
                "schema": {"type": "object", "properties": {"type": {"type": "string"}, "title": {"type": "string"},
                                                            "status": {"type": "integer"}, "detail": {"type": "string"},
                                                            "errors": {"type": "object"}}}}}}},
        },
    }


@bp.get("/openapi.json")
def spec():
    return build_spec(current_app)
