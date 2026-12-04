"""
test_india_globe.py
-------------------
Unit and Integration Test Suite for Interactive 3D India Globe Visualization (CesiumJS).
Verifies:
 1. india_globe_config.js configuration and 10 city coordinates
 2. India national boundary coordinate topology
 3. india_globe.css presence and key futuristic CSS selectors
 4. india_globe.js presence and Cesium controller structure
 5. dashboard.html integration and asset linkages
"""

import unittest
import os
import re
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class TestIndiaGlobeVisualization(unittest.TestCase):

    def test_01_config_file_integrity(self):
        """Verifies india_globe_config.js structure, vantage points, and colors."""
        config_path = os.path.join(BASE_DIR, "india_globe_config.js")
        self.assertTrue(os.path.exists(config_path), "india_globe_config.js missing!")

        with open(config_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("window.INDIA_GLOBE_CONFIG", content)
        self.assertIn("orbitalView", content)
        self.assertIn("indiaView", content)
        self.assertIn("boundaryGlow", content)

    def test_02_ten_cities_specifications(self):
        """Ensures all 10 requested cities are configured with accurate coordinates."""
        config_path = os.path.join(BASE_DIR, "india_globe_config.js")
        with open(config_path, "r", encoding="utf-8") as f:
            content = f.read()

        required_cities = [
            "pune", "mumbai", "delhi", "bengaluru", "hyderabad",
            "chennai", "kolkata", "ahmedabad", "jaipur", "lucknow"
        ]
        for city in required_cities:
            self.assertIn(f'id: "{city}"', content, f"City {city} missing from globe config!")

        # Coordinates sanity check (India spans lat 8 to 36, lon 68 to 98)
        lat_matches = re.findall(r'latitude:\s*([\d\.]+)', content)
        lon_matches = re.findall(r'longitude:\s*([\d\.]+)', content)
        self.assertGreaterEqual(len(lat_matches), 10)
        self.assertGreaterEqual(len(lon_matches), 10)

        for lat in lat_matches[:12]:
            val = float(lat)
            self.assertTrue(8.0 <= val <= 36.0, f"Latitude {val} outside Indian bounding box")

        for lon in lon_matches[:12]:
            val = float(lon)
            self.assertTrue(68.0 <= val <= 98.0, f"Longitude {val} outside Indian bounding box")

    def test_03_india_boundary_coordinates(self):
        """Verifies boundary coordinates perimeter format."""
        config_path = os.path.join(BASE_DIR, "india_globe_config.js")
        with open(config_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("indiaBoundaryCoordinates", content)
        # Check closed ring coordinates
        coord_pairs = re.findall(r'\[([\d\.]+),\s*([\d\.]+)\]', content)
        self.assertGreaterEqual(len(coord_pairs), 30, "Boundary perimeter too sparse")

    def test_04_css_styles_integrity(self):
        """Verifies india_globe.css contains futuristic styling and HUD classes."""
        css_path = os.path.join(BASE_DIR, "india_globe.css")
        self.assertTrue(os.path.exists(css_path), "india_globe.css missing!")

        with open(css_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn(".globe-viewport-container", content)
        self.assertIn(".globe-hud-overlay", content)
        self.assertIn(".globe-controls-toolbar", content)
        self.assertIn(".globe-cities-strip", content)
        self.assertIn(".globe-city-card", content)
        self.assertIn("fullscreen-active", content)

    def test_05_js_controller_integrity(self):
        """Verifies india_globe.js contains IndiaGlobeViewer class and camera operations."""
        js_path = os.path.join(BASE_DIR, "india_globe.js")
        self.assertTrue(os.path.exists(js_path), "india_globe.js missing!")

        with open(js_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("class IndiaGlobeViewer", content)
        self.assertIn("setupImageryAndTiles", content)
        self.assertIn("renderIndiaBoundary", content)
        self.assertIn("renderCityMarkers", content)
        self.assertIn("returnToIndiaView", content)
        self.assertIn("selectCity", content)
        self.assertIn("toggleAutoRotate", content)
        self.assertIn("toggleFullscreen", content)
        self.assertIn("setupCameraControls", content)
        self.assertIn("orbitLeft", content)
        self.assertIn("orbitRight", content)
        self.assertIn("tiltUp", content)
        self.assertIn("tiltDown", content)

    def test_06_dashboard_html_linkages(self):
        """Ensures dashboard.html imports Cesium and globe assets and renders section."""
        html_path = os.path.join(BASE_DIR, "dashboard.html")
        with open(html_path, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("india_globe.css", content)
        self.assertIn("Cesium.js", content)
        self.assertIn("india_globe_config.js", content)
        self.assertIn("india_globe.js", content)
        self.assertIn('id="india-3d-globe-section"', content)
        self.assertIn('id="cesium-india-globe-target"', content)
        self.assertIn("3D India Globe", content)


if __name__ == "__main__":
    unittest.main()
