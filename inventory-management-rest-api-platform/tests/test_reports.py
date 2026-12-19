import csv
import io


def test_low_stock_and_valuation(stocked):
    stocked.post("/stock/receipts", json={"product_id": 2, "warehouse_id": 2, "quantity": 3})
    low = stocked.get("/reports/low-stock", role="viewer").json["items"]
    assert [p["sku"] for p in low] == ["WID-002"]  # 3 <= reorder level 5; WID-001 has 10
    by_wh = {r["warehouse"]: r for r in stocked.get("/reports/valuation", role="viewer").json["items"]}
    assert by_wh["PUN"]["units"] == 10 and by_wh["PUN"]["cost_value"] == 25.0 and by_wh["BLR"]["retail_value"] == 12.0
    by_cat = stocked.get("/reports/valuation?by=category", role="viewer").json["items"]
    assert by_cat == [{"category": "widgets", "products": 2, "units": 13, "cost_value": 32.5, "retail_value": 52.0}]
    assert stocked.get("/reports/valuation?by=colour").status_code == 422


def test_csv_exports(stocked):
    r = stocked.get("/exports/products?format=csv", role="viewer")
    assert r.mimetype == "text/csv" and "attachment" in r.headers["Content-Disposition"]
    table = list(csv.DictReader(io.StringIO(r.get_data(as_text=True))))
    assert [row["sku"] for row in table] == ["WID-001", "WID-002"] and table[0]["available"] == "10"
    m = stocked.get("/reports/movements", role="viewer", headers={"Accept": "text/csv"})
    assert m.get_data(as_text=True).splitlines()[0] == "day,kind,movements,units"
    assert stocked.get("/reports/movements?from=2026-13", role="viewer").status_code == 422
