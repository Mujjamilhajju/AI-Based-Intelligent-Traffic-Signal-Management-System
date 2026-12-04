"""
test_multi_city_manager.py
--------------------------
Unit test suite for MultiCityManager (Stage 7.2 Phase 3).
"""

import unittest
import os
import tempfile
from stage7_city_intelligence.city_registry import get_city_registry
from stage7_city_intelligence.tomtom_client import TomTomClient
from stage7_city_intelligence.traffic_database import TrafficDatabase
from stage7_city_intelligence.multi_city_manager import MultiCityManager


class TestMultiCityManager(unittest.TestCase):

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp_dir, "test_mgr.db")
        self.database = TrafficDatabase(db_path=self.db_path)
        self.tomtom_client = TomTomClient(force_mock=True)
        self.registry = get_city_registry()
        self.mgr = MultiCityManager(
            registry=self.registry,
            database=self.database,
            tomtom_client=self.tomtom_client
        )

    def tearDown(self):
        try:
            if os.path.exists(self.db_path):
                os.remove(self.db_path)
            os.rmdir(self.tmp_dir)
        except Exception:
            pass

    def test_collect_pune_traffic(self):
        res = self.mgr.collect_city_traffic("pune")
        self.assertTrue(res["success"])
        self.assertEqual(res["city_id"], "pune")
        self.assertGreater(res["observed_segments"], 0)
        self.assertGreater(res["average_speed_kmh"], 0.0)
        self.assertIn(res["overall_congestion"], ["LOW", "MODERATE", "HIGH", "CRITICAL"])
        self.assertGreaterEqual(res["incident_count"], 0)

    def test_multi_city_overview(self):
        # Collect for all
        self.mgr.collect_all_cities()
        overview = self.mgr.get_multi_city_overview()
        self.assertGreaterEqual(len(overview), 4)

        city_ids = [c["city_id"] for c in overview]
        self.assertIn("pune", city_ids)
        self.assertIn("mumbai", city_ids)
        self.assertIn("bengaluru", city_ids)
        self.assertIn("delhi", city_ids)

    def test_purge_cache_and_stale_data(self):
        purge_res = self.mgr.purge_cache_and_stale_data()
        self.assertTrue(purge_res["success"])
        self.assertIn("client_cache_cleared", purge_res)
        self.assertIn("database_purged", purge_res)


if __name__ == "__main__":
    unittest.main()
