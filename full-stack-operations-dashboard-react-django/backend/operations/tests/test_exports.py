import csv
import io

from .base import ApiTestCase


class ExportTests(ApiTestCase):
    def test_kpi_csv_is_scoped(self):
        r = self.as_("supervisor").get("/kpis/export.csv?days=3")
        self.assertEqual(r["Content-Type"], "text/csv")
        rows = list(csv.DictReader(io.StringIO(r.content.decode())))
        self.assertEqual(len(rows), 3)
        self.assertEqual({row["site"] for row in rows}, {"PUN"})
        self.assertEqual(len(self.as_("manager").get("/kpis/export.csv?days=3").content.decode().splitlines()), 7)

    def test_work_order_csv_uses_filters(self):
        self.make_wo(title="Pick A")
        self.make_wo(title="Pick B", status="cancelled")
        self.make_wo(site=self.b, title="Other site")
        r = self.as_("supervisor").get("/work-orders/export.csv?status=planned")
        rows = list(csv.DictReader(io.StringIO(r.content.decode())))
        self.assertEqual([row["title"] for row in rows], ["Pick A"])
        self.assertEqual(self.as_("supervisor").get("/work-orders/export.csv?ordering=bad").status_code, 422)
