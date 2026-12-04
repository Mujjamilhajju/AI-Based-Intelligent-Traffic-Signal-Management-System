"""
test_tomtom_incidents.py
------------------------
Unit test suite for TomTom Traffic Incidents Service (Stage 7.2 Phase 2).
"""

import unittest
from stage7_city_intelligence.tomtom_client import TomTomClient
from stage7_city_intelligence.tomtom_incidents_service import TomTomIncidentsService


class TestTomTomIncidentsService(unittest.TestCase):

    def setUp(self):
        self.client = TomTomClient(force_mock=True)
        self.incidents_service = TomTomIncidentsService(client=self.client)

    def test_bbox_incidents_retrieval(self):
        res = self.incidents_service.get_incidents_in_bbox(18.42, 73.74, 18.62, 73.98)
        self.assertTrue(res["success"])
        self.assertGreater(res["count"], 0)
        self.assertEqual(len(res["incidents"]), res["count"])

        first = res["incidents"][0]
        self.assertIn("category", first)
        self.assertIn("severity", first)
        self.assertIn("delay_seconds", first)
        self.assertIn("latitude", first)
        self.assertIn("longitude", first)
        self.assertIn(first["category"], ["ACCIDENT", "JAM", "ROAD_CLOSED", "LANE_CLOSED", "ROAD_WORKS", "HAZARD", "WEATHER", "OTHER"])

    def test_city_incidents_wrapper(self):
        city_dummy = {
            "city_id": "pune",
            "name": "Pune",
            "bounding_box": {"min_lat": 18.42, "min_lon": 73.74, "max_lat": 18.62, "max_lon": 73.98}
        }
        res = self.incidents_service.get_incidents_for_city(city_dummy)
        self.assertTrue(res["success"])
        self.assertEqual(res["city_id"], "pune")
        self.assertEqual(res["city_name"], "Pune")


if __name__ == "__main__":
    unittest.main()
