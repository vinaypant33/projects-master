from flask import Blueprint, request

from ..auth import ROLES, authenticate, current_user, hash_password, issue_token, require
from ..db import get_db, row, rows, transaction
from ..errors import NotFound
from ..validation import Field, validate

bp = Blueprint("auth", __name__)

LOGIN = {"email": Field(str, required=True, transform=str.lower), "password": Field(str, required=True)}
NEW_USER = {
    "email": Field(str, required=True, max_length=200, pattern=r"[^@\s]+@[^@\s]+\.[^@\s]+", transform=str.lower),
    "name": Field(str, required=True, max_length=100),
    "role": Field(str, required=True, choices=tuple(ROLES)),
    "password": Field(str, required=True, min_length=10, max_length=200),
}
UPDATE_USER = {"role": Field(str, choices=tuple(ROLES)), "active": Field(bool), "name": Field(str, max_length=100)}


@bp.post("/auth/token")
def token():
    body = validate(request.get_json(silent=True), LOGIN)
    user = authenticate(body["email"], body["password"])
    return {"access_token": issue_token(user["id"]), "token_type": "Bearer", "role": user["role"]}


@bp.get("/auth/me")
def me():
    user = current_user()
    return {**user, "permissions": sorted(ROLES[user["role"]])}


@bp.get("/users")
@require("users:manage")
def list_users():
    return {"items": rows(get_db().execute("SELECT id, email, name, role, active, created_at FROM users ORDER BY id"))}


@bp.post("/users")
@require("users:manage")
def create_user():
    body = validate(request.get_json(silent=True), NEW_USER)
    with transaction() as conn:
        cur = conn.execute("INSERT INTO users (email, name, role, password_hash) VALUES (?, ?, ?, ?)",
                           (body["email"], body["name"], body["role"], hash_password(body["password"])))
    user = row(get_db().execute("SELECT id, email, name, role, active FROM users WHERE id = ?", (cur.lastrowid,)).fetchone())
    return user, 201


@bp.patch("/users/<int:user_id>")
@require("users:manage")
def update_user(user_id: int):
    body = validate(request.get_json(silent=True), UPDATE_USER, partial=True)
    if body:
        sets = ", ".join(f"{k} = ?" for k in body)
        with transaction() as conn:
            conn.execute(f"UPDATE users SET {sets} WHERE id = ?", (*body.values(), user_id))
    user = row(get_db().execute("SELECT id, email, name, role, active FROM users WHERE id = ?", (user_id,)).fetchone())
    if user is None:
        raise NotFound(f"user {user_id} not found")
    return user
