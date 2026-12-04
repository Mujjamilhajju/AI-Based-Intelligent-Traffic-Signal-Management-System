"""
test_tomtom_flow.py
-------------------
Unit test suite for TomTom Traffic Flow Service (Stage 7.2 Phase 2).
"""

import unittest
from stage7_city_intelligence.tomtom_client import TomTomClient
from stage7_city_intelligence.tomtom_flow_service import TomTomFlowService


class TestTomTomFlowService(unittest.TestCase):

    def setUp(self):
        self.client = TomTomClient(force_mock=True)
        self.flow_service = TomTomFlowService(client=self.client)

    def test_point_flow_metrics(self):
        res = self.flow_service.get_flow_for_point(18.5204, 73.8567)
        self.assertTrue(res["success"])
        self.assertIn("current_speed_kmh", res)
        self.assertIn("free_flow_speed_kmh", res)
        self.assertIn("traffic_delay_percentage", res)
        self.assertIn("congestion_level", res)
        self.assertIn(res["congestion_level"], ["LOW", "MODERATE", "HIGH", "CRITICAL"])
        self.assertGreaterEqual(res["traffic_delay_percentage"], 0.0)

    def test_segment_flow_calculation(self):
        sample_segment = {
            "segment_id": "test_seg_01",
            "name": "Test Arterial Road",
            "speed_limit_kmh": 50,
            "coordinates": {
                "start": {"lat": 18.5300, "lon": 73.8200},
                "end": {"lat": 18.5400, "lon": 73.8300}
            }
        }
        res = self.flow_service.get_flow_for_segment(sample_segment)
        self.assertTrue(res["success"])
        self.assertEqual(res["segment_id"], "test_seg_01")
        self.assertEqual(res["segment_name"], "Test Arterial Road")


if __name__ == "__main__":
    unittest.main()
