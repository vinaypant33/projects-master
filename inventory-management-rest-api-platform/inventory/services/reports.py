"""Read-only aggregates for dashboards and BI tools."""
from ..db import rows


def low_stock(conn) -> list:
    """Products whose available stock (all warehouses) is at or below their reorder level."""
    return rows(conn.execute(
        """SELECT p.id AS product_id, p.sku, p.name, p.category, p.reorder_level,
                  COALESCE(SUM(s.on_hand), 0) AS on_hand, COALESCE(SUM(s.reserved), 0) AS reserved,
                  COALESCE(SUM(s.on_hand - s.reserved), 0) AS available
           FROM products p LEFT JOIN stock_levels s ON s.product_id = p.id
           WHERE p.active = 1
           GROUP BY p.id HAVING available <= p.reorder_level
           ORDER BY available - p.reorder_level, p.sku"""))


def valuation(conn, by: str = "warehouse") -> list:
    group = {"warehouse": "w.code", "category": "p.category"}[by]
    return rows(conn.execute(
        f"""SELECT {group} AS {by}, COUNT(DISTINCT p.id) AS products, SUM(s.on_hand) AS units,
                   ROUND(SUM(s.on_hand * p.unit_cost), 2) AS cost_value,
                   ROUND(SUM(s.on_hand * p.unit_price), 2) AS retail_value
            FROM stock_levels s JOIN products p ON p.id = s.product_id JOIN warehouses w ON w.id = s.warehouse_id
            WHERE s.on_hand > 0 GROUP BY 1 ORDER BY cost_value DESC"""))


def movement_summary(conn, date_from: str = None, date_to: str = None) -> list:
    where, params = [], []
    if date_from:
        where.append("m.created_at >= ?")
        params.append(date_from)
    if date_to:
        where.append("m.created_at < date(?, '+1 day')")
        params.append(date_to)
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    return rows(conn.execute(
        f"""SELECT substr(m.created_at, 1, 10) AS day, m.kind, COUNT(*) AS movements, SUM(m.quantity) AS units
            FROM stock_movements m {clause} GROUP BY 1, 2 ORDER BY 1, 2""", params))
