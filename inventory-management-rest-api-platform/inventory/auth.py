"""Authentication (signed bearer tokens) and role-based access control.

Users log in with e-mail and password (stored as a salted hash) and receive a
token signed with the app's secret (itsdangerous, which ships with Flask). The
token carries only the user id; role and active flag are read from the
database on every request, so demoting or disabling a user takes effect
immediately.

Roles grant permissions; endpoints ask for a permission, not a role:

    viewer   read products, stock and reports
    clerk    + receive stock, reserve, release and fulfil orders
    manager  + edit products and warehouses, adjust and transfer stock, manage webhooks
    admin    + manage users
"""
from functools import wraps

from flask import current_app, g, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db, row
from .errors import Forbidden, Unauthorized

VIEWER = {"products:read", "warehouses:read", "stock:read", "reports:read"}
CLERK = VIEWER | {"stock:receive", "stock:reserve"}
MANAGER = CLERK | {"products:write", "warehouses:write", "stock:adjust", "stock:transfer", "webhooks:manage",
                   "audit:read"}
ADMIN = MANAGER | {"users:manage"}
ROLES = {"viewer": VIEWER, "clerk": CLERK, "manager": MANAGER, "admin": ADMIN}


def hash_password(password: str) -> str:
    return generate_password_hash(password, method="pbkdf2:sha256:200000")


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="inventory-api-token")


def issue_token(user_id: int) -> str:
    return _serializer().dumps({"uid": user_id})


def authenticate(email: str, password: str) -> dict:
    user = row(get_db().execute("SELECT * FROM users WHERE email = ? AND active = 1", (email.lower(),)).fetchone())
    if user is None or not check_password_hash(user["password_hash"], password):
        raise Unauthorized("invalid e-mail or password")
    return user


def current_user() -> dict:
    if "user" in g:
        return g.user
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise Unauthorized("missing bearer token", hint="POST /api/v1/auth/token to get one")
    try:
        data = _serializer().loads(header[7:], max_age=current_app.config["TOKEN_MAX_AGE"])
    except SignatureExpired:
        raise Unauthorized("token expired")
    except BadSignature:
        raise Unauthorized("invalid token")
    user = row(get_db().execute("SELECT id, email, name, role, active FROM users WHERE id = ?",
                                (data["uid"],)).fetchone())
    if user is None or not user["active"]:
        raise Unauthorized("user is disabled")
    g.user = user
    return user


def can(user: dict, permission: str) -> bool:
    return permission in ROLES[user["role"]]


def require(permission: str):
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not can(user, permission):
                raise Forbidden(f"role '{user['role']}' lacks permission '{permission}'", permission=permission)
            return view(*args, **kwargs)
        wrapper.permission = permission  # read by the OpenAPI generator
        return wrapper
    return decorator
