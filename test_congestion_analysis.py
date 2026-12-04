"""
test_congestion_analysis.py
Automated Unit Tests for Traffic Delay Percentage & Congestion Tier Classification.
"""

import unittest
from stage7_city_intelligence.traffic_delay_calculator import calculate_traffic_delay_percentage
from stage7_city_intelligence.congestion_analyzer import (
    CongestionAnalyzer,
    classify_congestion,
    TIER_LOW,
    TIER_MODERATE,
    TIER_HIGH,
    TIER_CRITICAL
)


class TestCongestionAnalysis(unittest.TestCase):
    """Test suite for traffic delay calculation and congestion categorization."""

    def test_delay_percentage_formula_exact(self):
        """
        Verifies formula:
        Traffic Delay Percentage = ((Traffic Duration - Static Duration) / Static Duration) * 100
        """
        # Static = 100s, Traffic = 150s -> Delay = 50.0%
        delay_pct = calculate_traffic_delay_percentage(traffic_duration_s=150.0, static_duration_s=100.0)
        self.assertEqual(delay_pct, 50.0)

        # Static = 200s, Traffic = 230s -> Delay = 15.0%
        delay_pct2 = calculate_traffic_delay_percentage(traffic_duration_s=230.0, static_duration_s=200.0)
        self.assertEqual(delay_pct2, 15.0)

        # Static = 100s, Traffic = 180s -> Delay = 80.0%
        delay_pct3 = calculate_traffic_delay_percentage(traffic_duration_s=180.0, static_duration_s=100.0)
        self.assertEqual(delay_pct3, 80.0)

    def test_zero_and_negative_delay_handling(self):
        """Verifies zero delay when traffic <= static duration."""
        # Exact match -> 0% delay
        self.assertEqual(calculate_traffic_delay_percentage(100.0, 100.0), 0.0)
        # Faster than static (free flow) -> 0% delay
        self.assertEqual(calculate_traffic_delay_percentage(80.0, 100.0), 0.0)

    def test_zero_static_duration_protection(self):
        """Verifies division-by-zero protection returns 0.0% safely."""
        self.assertEqual(calculate_traffic_delay_percentage(50.0, 0.0), 0.0)
        self.assertEqual(calculate_traffic_delay_percentage(0.0, 0.0), 0.0)

    def test_tier_classification_boundaries(self):
        """
        Verifies classification tiers:
        - LOW: <= 15%
        - MODERATE: 16% - 40%
        - HIGH: 41% - 75%
        - CRITICAL: > 75%
        """
        self.assertEqual(classify_congestion(0.0), TIER_LOW)
        self.assertEqual(classify_congestion(14.9), TIER_LOW)
        self.assertEqual(classify_congestion(15.0), TIER_LOW)

        self.assertEqual(classify_congestion(15.1), TIER_MODERATE)
        self.assertEqual(classify_congestion(25.0), TIER_MODERATE)
        self.assertEqual(classify_congestion(40.0), TIER_MODERATE)

        self.assertEqual(classify_congestion(40.1), TIER_HIGH)
        self.assertEqual(classify_congestion(60.0), TIER_HIGH)
        self.assertEqual(classify_congestion(75.0), TIER_HIGH)

        self.assertEqual(classify_congestion(75.1), TIER_CRITICAL)
        self.assertEqual(classify_congestion(120.0), TIER_CRITICAL)

    def test_congestion_analyzer_disclaimer_and_metadata(self):
        """
        Verifies that CongestionAnalyzer clearly identifies classifications
        as project-defined and includes disclaimers.
        """
        analyzer = CongestionAnalyzer()
        res = analyzer.analyze(traffic_duration_s=250.0, static_duration_s=100.0)

        self.assertEqual(res["delay_percentage"], 150.0)
        self.assertEqual(res["tier"], TIER_CRITICAL)
        self.assertIn("disclaimer", res)
        self.assertIn("project-defined", res["disclaimer"].lower())


if __name__ == "__main__":
    unittest.main()
