"""
test_tomtom_client.py
---------------------
Unit test suite for TomTom API Client & Caching (Stage 7.2 Phase 2).
"""

import unittest
import time
from stage7_city_intelligence.tomtom_client import TomTomClient


class TestTomTomClient(unittest.TestCase):

    def setUp(self):
        # Force mock mode for deterministic offline evaluation
        self.client = TomTomClient(force_mock=True, cache_ttl_sec=2.0)

    def test_mock_flow_response_structure(self):
        status, data = self.client.get(
            "/traffic/services/4/flowSegmentData/absolute/10/json",
            {"point": "18.5204,73.8567"}
        )
        self.assertEqual(status, 200)
        self.assertIn("flowSegmentData", data)
        flow = data["flowSegmentData"]
        self.assertIn("currentSpeed", flow)
        self.assertIn("freeFlowSpeed", flow)
        self.assertIn("currentTravelTime", flow)
        self.assertIn("freeFlowTravelTime", flow)
        self.assertIn("confidence", flow)
        self.assertGreater(flow["currentSpeed"], 0.0)

    def test_mock_incidents_response_structure(self):
        status, data = self.client.get(
            "/traffic/services/5/incidentDetails/s3/73.74,18.42,73.98,18.62/10/-1/json",
            {"bbox": "73.74,18.42,73.98,18.62"}
        )
        self.assertEqual(status, 200)
        self.assertIn("incidents", data)
        self.assertGreater(len(data["incidents"]), 0)

    def test_cache_hits_and_purging(self):
        # First request: cache miss
        status1, _ = self.client.get("/traffic/services/4/flowSegmentData/absolute/10/json", {"point": "18.50,73.85"})
        self.assertEqual(self.client.cached_hits, 0)

        # Second request: cache hit
        status2, _ = self.client.get("/traffic/services/4/flowSegmentData/absolute/10/json", {"point": "18.50,73.85"})
        self.assertEqual(self.client.cached_hits, 1)

        # Explicit cache purge (cleaning consequences)
        cleared = self.client.clear_cache()
        self.assertGreater(cleared, 0)

        # Third request after purge: cache miss
        cached_hits_before = self.client.cached_hits
        status3, _ = self.client.get("/traffic/services/4/flowSegmentData/absolute/10/json", {"point": "18.50,73.85"})
        self.assertEqual(self.client.cached_hits, cached_hits_before)


if __name__ == "__main__":
    unittest.main()
