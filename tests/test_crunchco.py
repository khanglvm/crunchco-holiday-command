#!/usr/bin/env python3
"""End-to-end verification tests for CrunchCo Holiday Command."""
import json
import sys
import threading
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from server import BONUS_DIR, DEFAULT_DATASET, CrunchCoEngine, make_handler
from http.server import ThreadingHTTPServer


class TestCrunchCoCommand(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = CrunchCoEngine(DEFAULT_DATASET, BONUS_DIR)
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(cls.engine))
        cls.port = cls.srv.server_address[1]
        cls.t = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.t.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def get_json(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=10) as r:
            self.assertEqual(r.status, 200)
            return json.loads(r.read().decode("utf-8"))

    def test_health(self):
        d = self.get_json("/api/health")
        self.assertEqual(d["status"], "ok")

    def test_supplier_performance_kpi(self):
        d = self.get_json("/api/suppliers/performance")
        self.assertEqual(len(d["suppliers"]), 6)
        self.assertEqual(d["suppliers"][0]["supplierId"], "SUP-0001")
        self.assertAlmostEqual(d["suppliers"][0]["onTimeDeliveryPct"], 55.6, places=1)
        self.assertEqual(d["suppliers"][-1]["supplierId"], "SUP-0003")
        self.assertAlmostEqual(d["suppliers"][-1]["onTimeDeliveryPct"], 67.0, places=1)

    def test_fefo_next_expiring_skips_expired_and_under_21_days(self):
        d = self.get_json("/api/inventory/next-expiring/PART002?asOf=2026-12-11&minShelfDays=21")
        self.assertEqual(d["status"], "OK")
        lot = d["nextExpiringShippableLot"]
        self.assertEqual(lot["expirationDate"], "2027-01-02")
        self.assertGreater(lot["daysRemaining"], 21)
        self.assertEqual(d["summary"]["tooSoonLots"], 3)
        self.assertEqual(d["summary"]["expiredLots"], 0)

    def test_fefo_skips_expired_lots_for_part004(self):
        d = self.get_json("/api/inventory/next-expiring/PART004?asOf=2026-12-11&minShelfDays=21")
        self.assertGreaterEqual(d["summary"]["expiredLots"], 1)
        if d["nextExpiringShippableLot"]:
            self.assertGreater(d["nextExpiringShippableLot"]["daysRemaining"], 21)

    def test_dashboard_summary_and_issues(self):
        d = self.get_json("/api/dashboard/summary?asOf=2026-12-11&minShelfDays=21")
        self.assertGreater(d["kpis"]["expiringOrExpiredInventoryPct"], 50.0)
        self.assertEqual(d["kpis"]["totalSalesOrders"], 3620)
        self.assertGreaterEqual(len(d["issues"]), 4)
        self.assertEqual(d["revenueByProduct"][0]["productId"], "PROD007")


if __name__ == "__main__":
    unittest.main(verbosity=2)
