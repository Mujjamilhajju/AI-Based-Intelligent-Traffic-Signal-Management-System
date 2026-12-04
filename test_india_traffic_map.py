"""
test_india_traffic_map.py
-------------------------
Comprehensive Automated Validation Suite for Stage 7.3:
Interactive India-Wide Google Maps & Traffic Intelligence Visualization.

Validates:
 1. National configuration, bounds, and 7 core visualization modes
 2. 18-City discovery, schema conformance, and boundary definitions
 3. National Highways and Expressways GeoJSON geometry
 4. Intersections GeoJSON generation & city-level filtering
 5. Intersection detail drawer hygiene: Never substitutes missing values with 0
 6. Congestion heatmap generation and source attribution
 7. Incidents layer extraction
 8. Stage 8 AI prediction layer integration
"""

import unittest
from stage7_city_intelligence.india_map_config import (
    INDIA_CENTER,
    INDIA_BOUNDING_BOX,
    ZOOM_THRESHOLDS,
    TRAFFIC_MODES,
    NATIONAL_HIGHWAYS
)
from stage7_city_intelligence.city_registry import get_city_registry
from stage7_city_intelligence.map_data_adapter import MapDataAdapter
from stage7_city_intelligence.india_traffic_service import get_india_traffic_service


class TestIndiaTrafficMap(unittest.TestCase):

    def setUp(self):
        self.service = get_india_traffic_service()
        self.registry = get_city_registry()
        self.adapter = MapDataAdapter()

    def test_01_map_configuration(self):
        """Verifies national geographic bounds, zoom LODs, and 7 operational modes."""
        config = self.service.get_map_config()
        self.assertEqual(config["status"], "OPERATIONAL")
        self.assertAlmostEqual(config["center"]["lat"], 20.5937, places=2)
        self.assertAlmostEqual(config["center"]["lng"], 78.9629, places=2)
        self.assertIn("NATIONAL", config["zoom_thresholds"])
        self.assertIn("HIGHWAY", config["zoom_thresholds"])
        self.assertIn("CITY", config["zoom_thresholds"])
        self.assertIn("INTERSECTION", config["zoom_thresholds"])

        # Validate 7 modes exist
        mode_ids = [m["id"] for m in config["modes"]]
        expected_modes = [
            "NATIONAL_OVERVIEW",
            "CITY_EXPLORER",
            "HIGHWAY_INTELLIGENCE",
            "INTERSECTION_INTELLIGENCE",
            "CONGESTION_HEATMAP",
            "AI_PREDICTION",
            "INCIDENT_MONITORING"
        ]
        for em in expected_modes:
            self.assertIn(em, mode_ids)

    def test_02_cities_discovery_and_count(self):
        """Ensures all 18 registered cities are discovered and correctly structured."""
        cities = self.service.get_cities_summary()
        self.assertGreaterEqual(len(cities), 18)

        city_ids = [c["city_id"] for c in cities]
        required_cities = [
            "pune", "mumbai", "bengaluru", "delhi",
            "hyderabad", "chennai", "kolkata", "ahmedabad",
            "jaipur", "lucknow", "nagpur", "nashik",
            "surat", "indore", "bhopal", "chandigarh",
            "kochi", "visakhapatnam"
        ]
        for rc in required_cities:
            self.assertIn(rc, city_ids, f"Required city {rc} missing from registry!")

        # Verify city schema
        for c in cities:
            self.assertIn("name", c)
            self.assertIn("state", c)
            self.assertIn("center", c)
            self.assertIn("lat", c["center"])
            self.assertIn("lon", c["center"])
            self.assertGreater(c["intersection_count"], 0)
            self.assertGreater(c["road_segment_count"], 0)

    def test_03_highways_geojson(self):
        """Verifies national highway GeoJSON generation."""
        geojson = self.service.get_highways_geojson()
        self.assertEqual(geojson["type"], "FeatureCollection")
        self.assertGreaterEqual(len(geojson["features"]), 5)

        names = [f["properties"]["name"] for f in geojson["features"]]
        self.assertTrue(any("NH 48" in n or "48" in n for n in names))
        self.assertTrue(any("NH 44" in n or "44" in n for n in names))
        self.assertTrue(any("Mumbai-Pune" in n for n in names))

        # Check coordinate format [lng, lat]
        for feat in geojson["features"]:
            self.assertEqual(feat["geometry"]["type"], "LineString")
            coords = feat["geometry"]["coordinates"]
            self.assertGreaterEqual(len(coords), 2)
            # Longitude should be between 65 and 100 for India
            self.assertTrue(65 <= coords[0][0] <= 100)
            # Latitude should be between 5 and 40 for India
            self.assertTrue(5 <= coords[0][1] <= 40)

    def test_04_intersections_geojson_and_city_filtering(self):
        """Tests intersection GeoJSON generation nationally and by city."""
        all_intersections = self.service.get_intersections_geojson()
        self.assertEqual(all_intersections["type"], "FeatureCollection")
        self.assertGreaterEqual(len(all_intersections["features"]), 50)

        # Filter by Hyderabad
        hyd_intersections = self.service.get_intersections_geojson(city_id="hyderabad")
        self.assertEqual(hyd_intersections["type"], "FeatureCollection")
        self.assertGreaterEqual(len(hyd_intersections["features"]), 3)
        for feat in hyd_intersections["features"]:
            self.assertEqual(feat["properties"]["city_id"], "hyderabad")
            self.assertIn("intersection_id", feat["properties"])
            self.assertIn("approaches", feat["properties"])

    def test_05_intersection_detail_strict_hygiene(self):
        """
        Tests slide-out drawer details.
        CRITICAL: Never substitutes missing sensor values with 0.
        """
        # Test an intersection with no live hardware sensor attached
        detail = self.service.get_intersection_detail("hyd_gachibowli")
        self.assertIsNotNone(detail)
        self.assertEqual(detail["city_id"], "hyderabad")
        self.assertEqual(detail["intersection_id"], "hyd_gachibowli")
        
        # If no sensor data, volume and speed MUST NOT be 0
        if not detail["has_sensor_data"]:
            self.assertEqual(detail["traffic_volume"], "N/A")
            self.assertEqual(detail["current_speed_kmh"], "N/A")
            self.assertEqual(detail["free_flow_speed_kmh"], "N/A")
            self.assertEqual(detail["queue_length_m"], "N/A")

        # Unknown intersection returns None
        unknown = self.service.get_intersection_detail("non_existent_junction")
        self.assertIsNone(unknown)

    def test_06_congestion_heatmap_geojson(self):
        """Verifies heatmap FeatureCollection and normalized weights."""
        heatmap = self.service.get_congestion_heatmap()
        self.assertEqual(heatmap["type"], "FeatureCollection")
        for feat in heatmap["features"]:
            self.assertEqual(feat["geometry"]["type"], "Point")
            weight = feat["properties"]["weight"]
            self.assertTrue(0.0 <= weight <= 1.0)
            self.assertIn("congestion_level", feat["properties"])

    def test_07_incidents_geojson(self):
        """Verifies incidents layer format."""
        incidents = self.service.get_incidents_geojson()
        self.assertEqual(incidents["type"], "FeatureCollection")
        # Structure is valid GeoJSON FeatureCollection
        self.assertIn("features", incidents)

    def test_08_ai_predictions_geojson(self):
        """Verifies Stage 8 AI prediction layer integration in GeoJSON."""
        preds = self.service.get_ai_predictions_geojson(city_id="pune", horizon_minutes=30)
        self.assertEqual(preds["type"], "FeatureCollection")
        self.assertIn("features", preds)
        if len(preds["features"]) > 0:
            first = preds["features"][0]
            self.assertTrue(first["properties"]["is_prediction"])
            self.assertEqual(first["properties"]["horizon_minutes"], 30)
            self.assertEqual(first["properties"]["provider"], "stage8_ai_engine")


if __name__ == "__main__":
    unittest.main()
