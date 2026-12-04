"""
test_city_registry.py
---------------------
Unit test suite for Declarative City Registry (Stage 7.2 Phase 2).
"""

import unittest
from stage7_city_intelligence.city_registry import CityRegistry, get_city_registry


class TestCityRegistry(unittest.TestCase):

    def setUp(self):
        self.registry = get_city_registry()

    def test_load_all_target_cities(self):
        city_ids = self.registry.get_city_ids()
        self.assertIn("pune", city_ids)
        self.assertIn("mumbai", city_ids)
        self.assertIn("bengaluru", city_ids)
        self.assertIn("delhi", city_ids)
        self.assertGreaterEqual(len(city_ids), 4)

    def test_city_pune_metadata(self):
        pune = self.registry.get_city("pune")
        self.assertIsNotNone(pune)
        self.assertEqual(pune["name"], "Pune")
        self.assertEqual(pune["state"], "Maharashtra")
        self.assertEqual(pune["country"], "India")
        self.assertIn("lat", pune["center_coordinates"])
        self.assertIn("lon", pune["center_coordinates"])
        self.assertGreater(len(pune["road_segments"]), 0)
        self.assertGreater(len(pune["intersections"]), 0)

    def test_coordinate_lookup(self):
        # Pune University Circle coordinates should match Pune bounding box
        city = self.registry.find_city_by_coordinates(18.5385, 73.8296)
        self.assertIsNotNone(city)
        self.assertEqual(city["city_id"], "pune")

        # BKC coordinates should match Mumbai bounding box
        mumbai = self.registry.find_city_by_coordinates(19.0594, 72.8510)
        self.assertIsNotNone(mumbai)
        self.assertEqual(mumbai["city_id"], "mumbai")

        # Unknown coordinate out of bounds
        unknown = self.registry.find_city_by_coordinates(0.0, 0.0)
        self.assertIsNone(unknown)

    def test_segments_and_intersections_access(self):
        segments = self.registry.get_city_segments("pune")
        self.assertTrue(any("Ganeshkhind" in s["name"] for s in segments))

        intersections = self.registry.get_city_intersections("delhi")
        self.assertTrue(any("ITO" in i["name"] for i in intersections))


if __name__ == "__main__":
    unittest.main()
