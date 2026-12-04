"""
test_traffic_database.py
------------------------
Unit test suite for Traffic Database Engine (Stage 7.2 Phase 3).
"""

import unittest
import os
import tempfile
import time
from stage7_city_intelligence.traffic_database import TrafficDatabase


class TestTrafficDatabase(unittest.TestCase):

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.tmp_dir, "test_traffic.db")
        self.db = TrafficDatabase(db_path=self.db_path)

    def tearDown(self):
        try:
            if os.path.exists(self.db_path):
                os.remove(self.db_path)
            os.rmdir(self.tmp_dir)
        except Exception:
            pass

    def test_city_upsert_and_retrieval(self):
        city_data = {
            "city_id": "pune",
            "name": "Pune",
            "state": "Maharashtra",
            "country": "India",
            "center_coordinates": {"lat": 18.5204, "lon": 73.8567},
            "bounding_box": {"min_lat": 18.42, "min_lon": 73.74, "max_lat": 18.62, "max_lon": 73.98},
            "collection_interval_seconds": 120
        }
        self.db.upsert_city(city_data)

        # Upsert segment
        seg_data = {
            "segment_id": "pune_seg_01",
            "name": "Ganeshkhind Road",
            "road_type": "arterial",
            "speed_limit_kmh": 50,
            "coordinates": {
                "start": {"lat": 18.5385, "lon": 73.8295},
                "end": {"lat": 18.5308, "lon": 73.8475}
            }
        }
        self.db.upsert_segment("pune", seg_data)

        # Record observation
        obs_id = self.db.record_traffic_observation(
            segment_id="pune_seg_01",
            city_id="pune",
            provider="tomtom",
            current_speed_kmh=32.5,
            free_flow_speed_kmh=50.0,
            travel_time_sec=72.0,
            delay_percentage=35.0,
            congestion_level="MODERATE",
            confidence=0.9
        )
        self.assertGreater(obs_id, 0)

        # Retrieve observations
        latest = self.db.get_latest_observations("pune")
        self.assertEqual(len(latest), 1)
        self.assertEqual(latest[0]["segment_id"], "pune_seg_01")
        self.assertEqual(latest[0]["current_speed_kmh"], 32.5)

    def test_incident_upsert_and_active_retrieval(self):
        incident = {
            "incident_id": "inc_pune_01",
            "category": "ACCIDENT",
            "severity": "MODERATE",
            "description": "Two-vehicle collision",
            "delay_seconds": 300,
            "length_meters": 500,
            "road_name": "Karve Road",
            "latitude": 18.5080,
            "longitude": 73.8270
        }
        self.db.upsert_traffic_incident(incident, city_id="pune")

        active = self.db.get_active_incidents("pune")
        self.assertEqual(len(active), 1)
        self.assertEqual(active[0]["incident_id"], "inc_pune_01")
        self.assertEqual(active[0]["category"], "ACCIDENT")

    def test_data_purging(self):
        # Insert old observation
        old_time = time.time() - (30 * 86400.0)  # 30 days old
        self.db.record_traffic_observation(
            segment_id="pune_seg_01",
            city_id="pune",
            provider="tomtom",
            current_speed_kmh=40.0,
            free_flow_speed_kmh=50.0,
            travel_time_sec=60.0,
            delay_percentage=0.0,
            congestion_level="LOW",
            confidence=0.9,
            timestamp=old_time
        )
        # Purge
        counts = self.db.purge_old_data(observations_retention_days=14)
        self.assertEqual(counts["observations"], 1)


if __name__ == "__main__":
    unittest.main()
