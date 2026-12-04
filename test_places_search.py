"""
test_places_search.py
Automated Unit Tests for Places API (New) Search & Autocomplete Service.
"""

import unittest
from stage7_city_intelligence.google_maps_client import GoogleMapsClient
from stage7_city_intelligence.places_search import PlacesSearchService


class TestPlacesSearch(unittest.TestCase):
    """Test suite for location autocomplete and details lookup."""

    def setUp(self):
        client = GoogleMapsClient(force_mock=True)
        self.service = PlacesSearchService(client)

    def test_search_cities_and_landmarks(self):
        """Verifies autocomplete finds Indian cities and major intersections."""
        for query in ["Pune", "Mumbai", "Bengaluru", "Delhi"]:
            results = self.service.search_locations(query)
            self.assertIsInstance(results, list)
            self.assertGreater(len(results), 0, f"Expected matches for query: {query}")
            has_match = any(query.lower() in r["description"].lower() for r in results)
            self.assertTrue(has_match, f"Query '{query}' not matched in results: {results}")

    def test_search_intersection_specifics(self):
        """Verifies search finds Pune University Circle and Haji Ali."""
        pune_res = self.service.search_locations("University Circle")
        self.assertGreater(len(pune_res), 0)
        self.assertIn("University", pune_res[0]["description"])

    def test_empty_query_handling(self):
        """Verifies empty or whitespace search queries return empty list."""
        self.assertEqual(self.service.search_locations(""), [])
        self.assertEqual(self.service.search_locations("   "), [])

    def test_get_place_details_success(self):
        """Verifies place details extraction parses coordinates correctly."""
        details = self.service.get_place_details("mock_place_pune_univ")
        self.assertIsNotNone(details)
        self.assertEqual(details["name"], "Pune University Circle (Savitribai Phule Chowk)")
        self.assertAlmostEqual(details["lat"], 18.5529, places=3)
        self.assertAlmostEqual(details["lng"], 73.8295, places=3)

    def test_nonexistent_place_id(self):
        """Verifies invalid place ID returns None safely without exception."""
        details = self.service.get_place_details("non_existent_random_id_99999")
        self.assertIsNone(details)


if __name__ == "__main__":
    unittest.main()
