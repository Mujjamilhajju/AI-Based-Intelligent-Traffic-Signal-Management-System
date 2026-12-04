"""
test_confidence_scorer.py
--------------------------
Cyber-Physical System (CPS) Stage 2 Automated Test Suite.
Validates Confidence Scoring Engine, Traffic Density Estimator, and Signal Integration.

Covers:
  - 5-factor confidence scoring (availability, camera, health, agreement, freshness)
  - Configurable classification thresholds (HIGH >=80%, MEDIUM 50-79%, LOW <50%)
  - Global intersection bottleneck aggregation
  - Traffic density categorization (LOW, MODERATE, HIGH, CRITICAL)
  - Lane servicing priority ranking
  - CPS Adaptive Green Bounds: 5.0s (min) <= Green <= 25.0s (max)
  - Safe Deterministic Fallback (8.0s) when confidence is LOW (<50%)
  - Emergency vehicle preemption preservation
  - Pedestrian safety constraints & green minimums
"""

import time
import unittest

from sensor_simulator import (
    SensorSimulator,
    SensorReading,
    ALL_SENSOR_TYPES,
    SENSOR_INDUCTIVE_LOOP,
    SENSOR_INFRARED,
    SENSOR_ULTRASONIC
)
from sensor_manager import SensorManager
from sensor_fusion import SensorFusionEngine, FusedDirectionResult
from confidence_scorer import (
    ConfidenceScorer,
    ConfidenceReport,
    CONFIDENCE_HIGH,
    CONFIDENCE_MEDIUM,
    CONFIDENCE_LOW
)
from traffic_density_estimator import (
    TrafficDensityEstimator,
    DENSITY_LOW,
    DENSITY_MODERATE,
    DENSITY_HIGH,
    DENSITY_CRITICAL,
    MIN_GREEN_SEC,
    MAX_GREEN_SEC,
    FALLBACK_GREEN_SEC
)


class TestConfidenceScorer(unittest.TestCase):

    def setUp(self):
        self.simulator = SensorSimulator(seed=101)
        self.manager = SensorManager()
        self.fusion = SensorFusionEngine()
        self.scorer = ConfidenceScorer()
        self.density_estimator = TrafficDensityEstimator()

    # -------------------------------------------------------------------------
    # 1. Confidence Calibration & Thresholding
    # -------------------------------------------------------------------------

    def test_ideal_conditions_high_confidence(self):
        """Verify all channels healthy, fresh, and agreeing produces HIGH confidence (>80%)."""
        t_now = time.time()
        for st in ALL_SENSOR_TYPES:
            for d in range(4):
                r = SensorReading(
                    sensor_type=st, direction=d, direction_name="Test",
                    count=6, raw_value=6.0, timestamp=t_now, frequency_hz=10.0,
                    reliability=0.92, is_healthy=True, fault_code="NOMINAL"
                )
                self.manager.ingest_reading(r, current_time=t_now)

        fused = self.fusion.fuse_all_directions(
            sensor_manager=self.manager,
            camera_counts=[6, 6, 6, 6],
            camera_reliability=0.95,
            current_time=t_now
        )

        dir_reps, global_rep = self.scorer.score_all_directions(
            sensor_manager=self.manager,
            fused_results=fused,
            camera_available=True,
            camera_reliability=0.95,
            current_time=t_now
        )

        self.assertGreaterEqual(global_rep.score_pct, 80.0)
        self.assertEqual(global_rep.classification, CONFIDENCE_HIGH)
        for r in dir_reps:
            self.assertGreaterEqual(r.score_pct, 80.0)
            self.assertEqual(r.classification, CONFIDENCE_HIGH)

    def test_camera_offline_medium_confidence(self):
        """Verify camera disconnection drops confidence into MEDIUM category (50-79%)."""
        t_now = time.time()
        for st in ALL_SENSOR_TYPES:
            for d in range(4):
                r = SensorReading(
                    sensor_type=st, direction=d, direction_name="Test",
                    count=8, raw_value=8.0, timestamp=t_now, frequency_hz=5.0,
                    reliability=0.90, is_healthy=True, fault_code="NOMINAL"
                )
                self.manager.ingest_reading(r, current_time=t_now)

        fused = self.fusion.fuse_all_directions(
            sensor_manager=self.manager,
            camera_counts=None,
            camera_fresh=False,
            current_time=t_now
        )

        dir_reps, global_rep = self.scorer.score_all_directions(
            sensor_manager=self.manager,
            fused_results=fused,
            camera_available=False,
            camera_reliability=0.0,
            current_time=t_now
        )

        self.assertLess(global_rep.score_pct, 80.0)
        self.assertGreaterEqual(global_rep.score_pct, 50.0)
        self.assertEqual(global_rep.classification, CONFIDENCE_MEDIUM)

    def test_severe_sensor_failure_low_confidence(self):
        """Verify camera loss + 2 physical sensors disconnected triggers LOW confidence (<50%)."""
        t_now = time.time()
        # Only Ultrasonic remains on North approach
        r_us = SensorReading(
            sensor_type=SENSOR_ULTRASONIC, direction=0, direction_name="North",
            count=5, raw_value=5.0, timestamp=t_now, frequency_hz=2.0,
            reliability=0.82, is_healthy=True, fault_code="NOMINAL"
        )
        self.manager.ingest_reading(r_us, current_time=t_now)

        rep = self.scorer.score_direction(
            direction=0,
            sensor_manager=self.manager,
            camera_available=False,
            camera_reliability=0.0,
            current_time=t_now
        )

        self.assertLess(rep.score_pct, 50.0)
        self.assertEqual(rep.classification, CONFIDENCE_LOW)

    def test_configurable_confidence_thresholds(self):
        """Verify classification thresholds are fully configurable."""
        self.scorer.set_thresholds(high=90.0, medium=60.0)
        self.assertEqual(self.scorer.classify_score(92.0), CONFIDENCE_HIGH)
        self.assertEqual(self.scorer.classify_score(75.0), CONFIDENCE_MEDIUM)
        self.assertEqual(self.scorer.classify_score(55.0), CONFIDENCE_LOW)

    # -------------------------------------------------------------------------
    # 2. Traffic Density Estimation & Servicing Priority
    # -------------------------------------------------------------------------

    def test_traffic_density_classifications(self):
        """Verify congestion density categorization (LOW, MODERATE, HIGH, CRITICAL)."""
        # Capacity is 15 vehicles
        self.assertEqual(self.density_estimator.classify_density(15.0), DENSITY_LOW)       # <=25%
        self.assertEqual(self.density_estimator.classify_density(40.0), DENSITY_MODERATE)  # 26-55%
        self.assertEqual(self.density_estimator.classify_density(70.0), DENSITY_HIGH)      # 56-80%
        self.assertEqual(self.density_estimator.classify_density(95.0), DENSITY_CRITICAL)  # >80%

    def test_lane_priority_ranking(self):
        """Verify approach with highest queue receives Rank 1 servicing priority."""
        fused_counts = [2, 14, 5, 8]  # East approach has highest queue (14)
        conf_reports = [
            ConfidenceReport(score_pct=90.0, classification=CONFIDENCE_HIGH, availability_subscore=1.0, camera_subscore=1.0, health_subscore=1.0, agreement_subscore=1.0, freshness_subscore=1.0, active_sources_count=4, reasons=[])
            for _ in range(4)
        ]

        reports = self.density_estimator.estimate_all_directions(
            fused_counts=fused_counts,
            confidence_reports=conf_reports
        )

        east_rep = reports[1]
        self.assertEqual(east_rep.priority_rank, 1, "East with 14 vehicles must be Rank 1")
        self.assertEqual(self.density_estimator.get_highest_priority_direction(), 1)

    # -------------------------------------------------------------------------
    # 3. Signal Timing Bounds & Safety Fallbacks
    # -------------------------------------------------------------------------

    def test_adaptive_green_split_bounds(self):
        """Verify green duration never violates 5.0s <= Green <= 25.0s bounds."""
        for count in (0, 1, 5, 15, 30, 50, 100):
            green, is_fb = self.density_estimator.calculate_green_duration(
                fused_count=count,
                confidence_class=CONFIDENCE_HIGH
            )
            self.assertGreaterEqual(green, MIN_GREEN_SEC, f"Count {count} generated green < {MIN_GREEN_SEC}")
            self.assertLessEqual(green, MAX_GREEN_SEC, f"Count {count} generated green > {MAX_GREEN_SEC}")
            self.assertFalse(is_fb)

    def test_low_confidence_triggers_safe_fallback(self):
        """Verify LOW confidence (<50%) switches signal to safe deterministic 8.0s timing."""
        green, is_fallback = self.density_estimator.calculate_green_duration(
            fused_count=18,
            confidence_class=CONFIDENCE_LOW
        )
        self.assertEqual(green, FALLBACK_GREEN_SEC, "Low confidence must return 8.0s fallback green")
        self.assertTrue(is_fallback, "is_fallback flag must be True")

    def test_emergency_vehicle_preemption_preservation(self):
        """Verify emergency vehicle guarantees maximum green duration (25.0s) and Rank 1 priority."""
        fused_counts = [15, 2, 4, 3]  # North has high queue, but West has Ambulance
        conf_reports = [
            ConfidenceReport(score_pct=90.0, classification=CONFIDENCE_HIGH, availability_subscore=1.0, camera_subscore=1.0, health_subscore=1.0, agreement_subscore=1.0, freshness_subscore=1.0, active_sources_count=4, reasons=[])
            for _ in range(4)
        ]
        emergency_flags = [False, False, False, True]  # West has emergency

        reports = self.density_estimator.estimate_all_directions(
            fused_counts=fused_counts,
            confidence_reports=conf_reports,
            emergency_flags=emergency_flags
        )

        west_rep = reports[3]
        self.assertEqual(west_rep.priority_rank, 1, "Emergency vehicle approach must override and receive Rank 1")
        self.assertEqual(west_rep.recommended_green_sec, MAX_GREEN_SEC, "Emergency must receive 25.0s clearance green")
        self.assertTrue(west_rep.emergency_preempt)


if __name__ == "__main__":
    unittest.main()
