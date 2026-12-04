"""
test_stage7_integration.py
Automated End-to-End Integration Tests for Stage 7 City Traffic Intelligence Subsystem.
"""

import unittest
from stage7_city_intelligence import (
    GoogleMapsClient,
    get_google_maps_client,
    PlacesSearchService,
    IntersectionManager,
    CityIntersection,
    IntersectionApproach,
    ApproachAnalyzer,
    TrafficIntelligenceEngine,
    UnavailableSignalProvider,
    CityDataValidator,
    CityDataValidationError,
    TIER_LOW,
    TIER_CRITICAL
)


class TestStage7Integration(unittest.TestCase):
    """End-to-end integration test suite for Stage 7 City Traffic Intelligence."""

    def setUp(self):
        self.client = GoogleMapsClient(force_mock=True)
        self.inter_mgr = IntersectionManager()
        self.analyzer = ApproachAnalyzer(maps_client=self.client)
        self.engine = TrafficIntelligenceEngine(min_green_s=5.0, max_green_s=25.0)

    def test_preseeded_intersections_available(self):
        """Verifies pre-seeded Indian intersections are loaded."""
        intersections = self.inter_mgr.list_intersections()
        self.assertGreaterEqual(len(intersections), 4)

        cities = {i.city for i in intersections}
        self.assertIn("Pune", cities)
        self.assertIn("Mumbai", cities)
        self.assertIn("Bengaluru", cities)
        self.assertIn("Delhi", cities)

    def test_pune_university_circle_traffic_analysis(self):
        """
        Executes complete analysis cycle for Pune University Circle:
        4 approaches (Ganeshkhind, Aundh, Baner, Pashan).
        """
        inter = self.inter_mgr.get_intersection("INT_PUNE_UNIV")
        self.assertIsNotNone(inter)
        self.assertEqual(len(inter.approaches), 4)

        # Analyze approaches
        results = self.analyzer.analyze_intersection(inter)
        self.assertIn("intersection_id", results)
        self.assertIn(results["intersection_id"], ("INT_PUNE_UNIV", "pune_univ_circle"))
        self.assertEqual(len(results["approaches"]), 4)

        # Approach priority ranking check
        ranks = [a["priority_rank"] for a in results["approaches"]]
        self.assertEqual(sorted(ranks), [1, 2, 3, 4])

        # Generate CPS-constrained recommendations
        recs = self.engine.calculate_recommendations(results["approaches"])
        self.assertEqual(recs["status"], "OPTIMAL_ADAPTIVE")
        self.assertIsNotNone(recs["dominant_approach"])

        # Check safety invariants on every approach
        for app_id, split in recs["recommended_splits"].items():
            green = split["green_s"]
            self.assertGreaterEqual(green, 5.0, f"Green time {green}s below min 5.0s on {app_id}")
            self.assertLessEqual(green, 25.0, f"Green time {green}s above max 25.0s on {app_id}")
            self.assertEqual(split["yellow_s"], 3.0)

    def test_emergency_vehicle_preemption(self):
        """
        Verifies emergency vehicle on an approach forces MAX green (25.0s)
        while holding other approaches to MIN green (5.0s) / all-red hold.
        """
        inter = self.inter_mgr.get_intersection("INT_PUNE_UNIV")
        results = self.analyzer.analyze_intersection(inter)

        emergency_app = "APP_PUNE_NORTH"
        recs = self.engine.calculate_recommendations(
            results["approaches"],
            emergency_approach_id=emergency_app
        )

        self.assertEqual(recs["status"], "EMERGENCY_OVERRIDE")
        self.assertEqual(recs["dominant_approach"], emergency_app)

        splits = recs["recommended_splits"]
        self.assertEqual(splits[emergency_app]["green_s"], 25.0)
        self.assertEqual(splits[emergency_app]["status"], "PREEMPTED_GREEN")

        # Other approaches held
        for app_id, split in splits.items():
            if app_id != emergency_app:
                self.assertEqual(split["green_s"], 5.0)
                self.assertEqual(split["status"], "ALL_RED_HOLD")

    def test_dynamic_custom_intersection_registration(self):
        """
        Verifies adding a custom 3-way T-junction intersection dynamically
        and analyzing it without error.
        """
        custom_data = {
            "intersection_id": "INT_CUSTOM_T_JUNCTION",
            "name": "Custom 3-Way T-Junction",
            "city": "Pune",
            "lat": 18.5204,
            "lng": 73.8567,
            "approaches": [
                {
                    "approach_id": "T_NORTH",
                    "name": "North Inflow",
                    "direction": "NORTH",
                    "start_lat": 18.5250,
                    "start_lng": 73.8567,
                    "lanes": 2
                },
                {
                    "approach_id": "T_EAST",
                    "name": "East Inflow",
                    "direction": "EAST",
                    "start_lat": 18.5204,
                    "start_lng": 73.8620,
                    "lanes": 2
                },
                {
                    "approach_id": "T_WEST",
                    "name": "West Inflow",
                    "direction": "WEST",
                    "start_lat": 18.5204,
                    "start_lng": 73.8500,
                    "lanes": 2
                }
            ]
        }

        # Validate with CityDataValidator
        validated = CityDataValidator.validate_intersection_dict(custom_data)
        inter = self.inter_mgr.register_intersection(validated)

        self.assertEqual(inter.intersection_id, "INT_CUSTOM_T_JUNCTION")
        self.assertEqual(len(inter.approaches), 3)

        # Analyze 3-way
        results = self.analyzer.analyze_intersection(inter)
        self.assertEqual(len(results["approaches"]), 3)
        recs = self.engine.calculate_recommendations(results["approaches"])
        self.assertEqual(len(recs["recommended_splits"]), 3)

    def test_data_validator_bounds_and_error_handling(self):
        """Verifies bounds validator rejects illegal coordinates and invalid data."""
        # Latitude out of bounds
        with self.assertRaises(CityDataValidationError):
            CityDataValidator.validate_coordinates(95.0, 73.85)

        # Longitude out of bounds
        with self.assertRaises(CityDataValidationError):
            CityDataValidator.validate_coordinates(18.52, -195.0)

        # Negative duration
        with self.assertRaises(CityDataValidationError):
            CityDataValidator.validate_travel_durations(-10.0, 50.0)

        # Empty intersection approaches
        with self.assertRaises(CityDataValidationError):
            CityDataValidator.validate_intersection_dict({
                "intersection_id": "BAD_INT",
                "name": "Bad",
                "lat": 18.5,
                "lng": 73.8,
                "approaches": []
            })


if __name__ == "__main__":
    unittest.main()
