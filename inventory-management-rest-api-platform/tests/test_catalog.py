def test_pagination_filters_and_sorting(api):
    for i in range(30):
        api.post("/products", json={"sku": f"P-{i:03d}", "name": f"Item {i}", "category": "a" if i % 3 else "b",
                                    "unit_cost": 1, "unit_price": float(i)})
    page = api.get("/products?per_page=10&page=2&category=a&sort=-unit_price").json
    assert page["total"] == 20 and page["pages"] == 2 and page["next"] is None
    assert "category=a" in page["prev"]
    prices = [p["unit_price"] for p in page["items"]]
    assert prices == sorted(prices, reverse=True)
    assert api.get("/products?q=Item 2").json["total"] == 11  # 2, 20-29
    assert api.get("/products?per_page=500").status_code == 422


def test_duplicate_sku_is_conflict(api):
    body = {"sku": "DUP-1", "name": "x", "category": "c", "unit_cost": 1, "unit_price": 1}
    assert api.post("/products", json=body).status_code == 201
    assert api.post("/products", json=body).status_code == 409


def test_if_match_protects_against_lost_updates(api):
    r = api.post("/products", json={"sku": "ETG-1", "name": "x", "category": "c", "unit_cost": 1, "unit_price": 1})
    tag = r.headers["ETag"]
    assert api.patch("/products/1", json={"name": "y"}).status_code == 428
    first = api.patch("/products/1", json={"name": "alice"}, headers={"If-Match": tag})
    second = api.patch("/products/1", json={"name": "bob"}, headers={"If-Match": tag})
    assert first.status_code == 200 and second.status_code == 412
    assert api.get("/products/1").json["name"] == "alice"


def test_delete_deactivates(stocked):
    tag = stocked.get("/products/2").headers["ETag"]
    assert stocked.delete("/products/2", headers={"If-Match": tag}).status_code == 204
    assert stocked.get("/products/2").json["active"] == 0
    r = stocked.post("/stock/receipts", json={"product_id": 2, "warehouse_id": 1, "quantity": 1})
    assert r.status_code == 409 and "inactive" in r.json["detail"]
