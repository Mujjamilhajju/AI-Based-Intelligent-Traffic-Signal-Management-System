"""
test_google_maps_client.py
Automated Unit Tests for GoogleMapsClient & Core HTTP Gateway.
"""

import unittest
from stage7_city_intelligence.google_maps_client import GoogleMapsClient


class TestGoogleMapsClient(unittest.TestCase):
    """Test suite for Google Maps HTTP Client and Security Isolation."""

    def setUp(self):
        # Force mock mode for isolated offline deterministic testing
        self.client = GoogleMapsClient(
            browser_api_key="TEST_BROWSER_KEY_12345",
            server_api_key="TEST_SERVER_KEY_67890",
            force_mock=True
        )

    def test_client_initialization_and_mock_mode(self):
        """Verifies that client properly reports mock mode."""
        self.assertTrue(self.client.is_mock_mode)

    def test_public_config_exposure_security(self):
        """
        CRITICAL SECURITY INVARIANT:
        Public config MUST expose the browser key for Maps JS,
        but MUST NEVER expose the secret server API key.
        """
        public_conf = self.client.get_public_config()
        self.assertEqual(public_conf["browser_key"], "TEST_BROWSER_KEY_12345")
        self.assertNotIn("TEST_SERVER_KEY_67890", str(public_conf))
        self.assertNotIn("server_api_key", public_conf)

    def test_places_autocomplete_offline_mock(self):
        """Verifies mock query returns valid predictions without network."""
        res = self.client.places_autocomplete("Pune")
        self.assertIn("predictions", res)
        self.assertGreater(len(res["predictions"]), 0)
        first_desc = res["predictions"][0]["description"]
        self.assertIn("Pune", first_desc)

    def test_place_details_offline_mock(self):
        """Verifies place details returns location coordinates."""
        details = self.client.place_details("mock_place_pune_univ")
        self.assertIn("result", details)
        self.assertIn("geometry", details["result"])
        loc = details["result"]["geometry"]["location"]
        self.assertIn("lat", loc)
        self.assertIn("lng", loc)
        self.assertAlmostEqual(loc["lat"], 18.5529, places=2)

    def test_routes_compute_offline_mock(self):
        """Verifies compute_routes returns traffic-aware duration."""
        res = self.client.compute_routes(
            origin_lat=18.5400,
            origin_lng=73.8200,
            dest_lat=18.5529,
            dest_lng=73.8295
        )
        self.assertIn("routes", res)
        self.assertGreater(len(res["routes"]), 0)
        route = res["routes"][0]
        self.assertIn("duration", route)
        self.assertIn("staticDuration", route)
        self.assertIn("polyline", route)

    def test_empty_keys_default_to_mock_mode(self):
        """Verifies that when keys are empty, client safely defaults to mock mode."""
        unkeyed_client = GoogleMapsClient(browser_api_key="", server_api_key="", force_mock=False)
        self.assertTrue(unkeyed_client.is_mock_mode)


if __name__ == "__main__":
    unittest.main()
