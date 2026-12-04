"""
test_daily_analytics.py
-----------------------
Unit test suite for Daily Traffic Analytics Engine (Stage 7.2 Phase 4).
"""

import unittest
import os
import tempfile
import time
from stage7_city_intelligence.traffic_database import TrafficDatabase
from stage7_city_intelligence.daily_analytics_engine import DailyAnalyticsEngine


class TestDailyAnalyticsEngine(unittest.TestCase):

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp_dir, "test_analytics.db")
        self.db = TrafficDatabase(db_path=self.db_path)
        self.analytics = DailyAnalyticsEngine(database=self.db)

        # Seed sample observations
        now = time.time()
        for i in range(10):
            spd = 25.0 + i * 2.0
            ff = 50.0
            delay = ((ff - spd) / ff) * 100.0
            self.db.record_traffic_observation(
                segment_id="pune_seg_01" if i % 2 == 0 else "pune_seg_02",
                city_id="pune",
                provider="tomtom",
                current_speed_kmh=spd,
                free_flow_speed_kmh=ff,
                travel_time_sec=70.0,
                delay_percentage=delay,
                congestion_level="MODERATE",
                confidence=0.85,
                timestamp=now - (i * 1800)  # spread across hours
            )

        # Seed sample incident
        self.db.upsert_traffic_incident({
            "incident_id": "inc_01",
            "category": "JAM",
            "severity": "MODERATE",
            "description": "Peak queue",
            "delay_seconds": 180,
            "length_meters": 300,
            "road_name": "Ganeshkhind Road",
            "latitude": 18.5385,
            "longitude": 73.8295
        }, city_id="pune")

    def tearDown(self):
        try:
            if os.path.exists(self.db_path):
                os.remove(self.db_path)
            os.rmdir(self.tmp_dir)
        except Exception:
            pass

    def test_compute_city_daily_analytics(self):
        res = self.analytics.compute_city_daily_analytics("pune")
        self.assertTrue(res["success"])
        self.assertEqual(res["city_id"], "pune")
        self.assertGreater(res["average_speed_kmh"], 0.0)
        self.assertGreater(res["median_speed_kmh"], 0.0)
        self.assertGreaterEqual(res["speed_deficit_index_pct"], 0.0)
        self.assertIn(res["congestion_classification"], ["LOW", "MODERATE", "HIGH", "CRITICAL"])
        self.assertGreater(len(res["most_congested_corridors"]), 0)
        self.assertEqual(res["total_incidents"], 1)

    def test_synthesize_cps_signal_bias(self):
        # 40% delay on 15s base green
        res = self.analytics.synthesize_cps_signal_bias(approach_delay_pct=40.0, base_green_seconds=15.0)
        self.assertIn("recommended_green_seconds", res)
        self.assertGreaterEqual(res["recommended_green_seconds"], 15.0)
        self.assertLessEqual(res["recommended_green_seconds"], 25.0)
        self.assertIn("bias_multiplier", res)


if __name__ == "__main__":
    unittest.main()
