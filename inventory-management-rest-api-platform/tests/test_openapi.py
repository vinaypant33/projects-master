def test_spec_covers_every_route(app):
    spec = app.test_client().get("/openapi.json").json
    assert spec["openapi"] == "3.0.3"
    routes = {r.rule for r in app.url_map.iter_rules() if r.endpoint not in ("static", "openapi.spec")}
    import re
    assert {re.sub(r"<(?:\w+:)?(\w+)>", r"{\1}", r) for r in routes} == set(spec["paths"])
    receipt = spec["paths"]["/api/v1/stock/receipts"]["post"]
    body = receipt["requestBody"]["content"]["application/json"]["schema"]
    assert body["required"] == ["product_id", "warehouse_id", "quantity"]
    assert body["properties"]["quantity"]["minimum"] == 1
    assert receipt["x-permission"] == "stock:receive"
    assert any(p["name"] == "Idempotency-Key" for p in receipt["parameters"])
    patch = spec["paths"]["/api/v1/products/{product_id}"]["patch"]
    assert any(p["name"] == "If-Match" and p["required"] for p in patch["parameters"])
