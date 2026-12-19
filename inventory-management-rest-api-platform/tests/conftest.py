import pytest

from inventory.app import create_app
from inventory.auth import hash_password
from inventory.db import transaction

PASSWORDS = {role: f"{role}-password-1" for role in ("admin", "manager", "clerk", "viewer")}
HASHES = {role: hash_password(pw) for role, pw in PASSWORDS.items()}  # pbkdf2 is slow on purpose: hash once


class Api:
    """Test client that logs in as a role and prefixes /api/v1."""

    def __init__(self, client):
        self.client = client
        self.tokens = {}

    def login(self, role):
        if role not in self.tokens:
            r = self.client.post("/api/v1/auth/token", json={"email": f"{role}@example.com", "password": PASSWORDS[role]})
            assert r.status_code == 200, r.json
            self.tokens[role] = r.json["access_token"]
        return {"Authorization": f"Bearer {self.tokens[role]}"}

    def call(self, method, path, role="manager", headers=None, **kw):
        h = {**(self.login(role) if role else {}), **(headers or {})}
        return getattr(self.client, method)(f"/api/v1{path}", headers=h, **kw)

    def get(self, path, **kw):
        return self.call("get", path, **kw)

    def post(self, path, **kw):
        return self.call("post", path, **kw)

    def patch(self, path, **kw):
        return self.call("patch", path, **kw)

    def delete(self, path, **kw):
        return self.call("delete", path, **kw)


@pytest.fixture()
def app(tmp_path):
    app = create_app({"DATABASE": str(tmp_path / "test.db"), "TESTING": True, "SECRET_KEY": "test"})
    with app.app_context():
        with transaction() as conn:
            for role in PASSWORDS:
                conn.execute("INSERT INTO users (email, name, role, password_hash) VALUES (?, ?, ?, ?)",
                             (f"{role}@example.com", role.title(), role, HASHES[role]))
    return app


@pytest.fixture()
def api(app):
    return Api(app.test_client())


@pytest.fixture()
def stocked(api):
    """Two products, two warehouses, 10 units of product 1 in warehouse 1."""
    for sku in ("WID-001", "WID-002"):
        assert api.post("/products", json={"sku": sku, "name": f"Widget {sku}", "category": "widgets",
                                           "unit_cost": 2.5, "unit_price": 4.0, "reorder_level": 5}).status_code == 201
    for code in ("PUN", "BLR"):
        assert api.post("/warehouses", json={"code": code, "name": code}).status_code == 201
    assert api.post("/stock/receipts", json={"product_id": 1, "warehouse_id": 1, "quantity": 10}).status_code == 201
    return api
