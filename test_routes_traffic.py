"""
test_routes_traffic.py
Automated Unit Tests for Routes API Traffic Analysis Client.
"""

import unittest
from stage7_city_intelligence.google_maps_client import GoogleMapsClient
from stage7_city_intelligence.routes_traffic_client import RoutesTrafficClient


class TestRoutesTraffic(unittest.TestCase):
    """Test suite for Routes API traffic-aware calculations and speed intervals."""

    def setUp(self):
        client = GoogleMapsClient(force_mock=True)
        self.routes_client = RoutesTrafficClient(client)

    def test_compute_approach_traffic_success(self):
        """Verifies corridor approach traffic computation returns required fields."""
        metrics = self.routes_client.compute_approach_traffic(
            approach_id="APP_PUNE_NORTH",
            approach_name="Aundh Road Corridor",
            start_lat=18.5620,
            start_lng=73.8180,
            dest_lat=18.5529,
            dest_lng=73.8295
        )

        self.assertEqual(metrics["approach_id"], "APP_PUNE_NORTH")
        self.assertIn("traffic_duration_s", metrics)
        self.assertIn("static_duration_s", metrics)
        self.assertIn("distance_m", metrics)
        self.assertIn("speed_intervals", metrics)
        self.assertIn("polyline", metrics)

        # Durations must be positive numbers
        self.assertGreater(metrics["traffic_duration_s"], 0.0)
        self.assertGreater(metrics["static_duration_s"], 0.0)
        self.assertGreater(metrics["distance_m"], 0.0)

    def test_traffic_duration_greater_or_equal_static(self):
        """Verifies traffic duration is >= static duration under congestion simulation."""
        metrics = self.routes_client.compute_approach_traffic(
            approach_id="APP_HEAVY",
            approach_name="Congested Arterial",
            start_lat=18.5000,
            start_lng=73.8000,
            dest_lat=18.5529,
            dest_lng=73.8295
        )
        self.assertGreaterEqual(metrics["traffic_duration_s"], metrics["static_duration_s"])

    def test_speed_interval_categories(self):
        """Verifies that speed intervals contain valid Google categories."""
        metrics = self.routes_client.compute_approach_traffic(
            approach_id="APP_TEST",
            approach_name="Test Road",
            start_lat=18.5400,
            start_lng=73.8200,
            dest_lat=18.5529,
            dest_lng=73.8295
        )
        intervals = metrics["speed_intervals"]
        self.assertIsInstance(intervals, list)
        valid_speeds = {"NORMAL", "SLOW", "TRAFFIC_JAM"}
        for item in intervals:
            self.assertIn("speed", item)
            self.assertIn(item["speed"], valid_speeds)


if __name__ == "__main__":
    unittest.main()
