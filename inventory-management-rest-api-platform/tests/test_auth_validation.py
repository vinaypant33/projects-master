import pytest


def test_login_and_me(api):
    me = api.get("/auth/me", role="clerk").json
    assert me["role"] == "clerk" and "stock:reserve" in me["permissions"] and "stock:adjust" not in me["permissions"]


def test_bad_password_and_missing_token(api):
    assert api.client.post("/api/v1/auth/token", json={"email": "admin@example.com", "password": "nope"}).status_code == 401
    r = api.get("/products", role=None)
    assert r.status_code == 401 and r.mimetype == "application/problem+json"
    assert api.get("/products", role=None, headers={"Authorization": "Bearer forged"}).status_code == 401


@pytest.mark.parametrize("role, method, path, body, allowed", [
    ("viewer", "get", "/products", None, True),
    ("viewer", "post", "/products", {}, False),
    ("clerk", "post", "/stock/adjustments", {}, False),
    ("manager", "get", "/users", None, False),
    ("admin", "get", "/users", None, True),
])
def test_role_permissions(api, role, method, path, body, allowed):
    r = api.call(method, path, role=role, json=body)
    assert (r.status_code != 403) == allowed


def test_disabled_user_loses_access_immediately(api):
    headers = api.login("viewer")
    assert api.get("/products", role="viewer").status_code == 200
    assert api.patch("/users/4", role="admin", json={"active": False}).status_code == 200
    assert api.client.get("/api/v1/products", headers=headers).status_code == 401


def test_admin_creates_user_with_validation(api):
    bad = api.post("/users", role="admin", json={"email": "x", "name": "", "role": "boss", "password": "short"})
    assert bad.status_code == 422
    assert set(bad.json["errors"]) == {"email", "name", "role", "password"}
    ok = api.post("/users", role="admin", json={"email": "New@Example.com", "name": "N", "role": "clerk",
                                                "password": "long-enough-pw"})
    assert ok.status_code == 201 and ok.json["email"] == "new@example.com"


def test_product_validation_lists_all_errors(api):
    r = api.post("/products", json={"sku": "a", "name": "x", "unit_cost": -1, "unit_price": "3", "colour": "red"})
    assert r.status_code == 422
    assert r.json["errors"] == {"colour": "unknown field", "sku": "must match [A-Z0-9][A-Z0-9-]{2,31}",
                                "category": "is required", "unit_cost": "must be >= 0", "unit_price": "must be a number"}


def test_non_json_body(api):
    r = api.post("/products", data="sku=1", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 422
