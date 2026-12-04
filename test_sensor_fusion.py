"""
test_sensor_fusion.py
----------------------
Cyber-Physical System (CPS) Stage 2 Automated Test Suite.
Validates Multi-Modal Sensor Simulation, Sensor Manager Ingestion, and Sensor Fusion Engine.

Covers:
  - Multi-sensor generation (Inductive Loop, Infrared, Ultrasonic)
  - Strict simulated data provenance (is_simulated == True)
  - Modality noise characteristics & configurable frequencies
  - Input boundary enforcement & out-of-range rejection (0 <= count <= 50)
  - Stale reading rejection (> 3.0s heartbeat limit)
  - Sensor disconnection & hardware fault matrix updates
  - Outlier & conflicting reading detection
  - Weighted convex fusion (anti-double-counting verification)
  - Camera disconnection fallback
  - Complete sensor starvation resilience
"""

import time
import unittest

from sensor_simulator import (
    SensorSimulator,
    SensorReading,
    ALL_SENSOR_TYPES,
    DIRECTION_NAMES,
    SENSOR_INDUCTIVE_LOOP,
    SENSOR_INFRARED,
    SENSOR_ULTRASONIC,
    MAX_VALID_QUEUE_LEN,
    STALE_THRESHOLD_SEC
)
from sensor_manager import SensorManager
from sensor_fusion import SensorFusionEngine, SOURCE_CAMERA


class TestSensorFusion(unittest.TestCase):

    def setUp(self):
        self.simulator = SensorSimulator(seed=42)
        self.manager = SensorManager()
        self.fusion = SensorFusionEngine()

    # -------------------------------------------------------------------------
    # 1. Multi-Sensor Simulation & Provenance Verification
    # -------------------------------------------------------------------------

    def test_multi_sensor_provenance_and_structure(self):
        """Verify all readings across all 4 directions explicitly declare is_simulated == True."""
        readings = self.simulator.generate_multi_sensor_readings(base_counts=[5, 6, 4, 5])
        self.assertEqual(len(readings), 3, "Must simulate exactly 3 sensor modalities")

        for st in ALL_SENSOR_TYPES:
            self.assertIn(st, readings)
            channel_readings = readings[st]
            self.assertEqual(len(channel_readings), 4, f"{st} must have 4 directional readings")
            for r in channel_readings:
                self.assertTrue(r.is_simulated, "CPS Safeguard: Telemetry must be stamped is_simulated=True")
                self.assertIn(r.direction, (0, 1, 2, 3))
                self.assertIn(r.direction_name, ("North", "East", "South", "West"))
                self.assertGreaterEqual(r.count, 0)
                self.assertTrue(r.is_healthy)
                self.assertEqual(r.fault_code, "NOMINAL")

    def test_sensor_frequencies_and_reliabilities(self):
        """Verify configurable sampling frequencies and baseline reliability ratings."""
        self.assertEqual(self.simulator.get_sensor_frequency(SENSOR_INDUCTIVE_LOOP), 10.0)
        self.assertEqual(self.simulator.get_sensor_frequency(SENSOR_INFRARED), 5.0)
        self.assertEqual(self.simulator.get_sensor_frequency(SENSOR_ULTRASONIC), 2.0)

        # Reconfigure frequency
        self.simulator.set_sensor_frequency(SENSOR_INDUCTIVE_LOOP, 20.0)
        self.assertEqual(self.simulator.get_sensor_frequency(SENSOR_INDUCTIVE_LOOP), 20.0)

        # Check inherent reliabilities
        self.assertAlmostEqual(self.simulator.sensor_reliabilities[SENSOR_INDUCTIVE_LOOP], 0.95)
        self.assertAlmostEqual(self.simulator.sensor_reliabilities[SENSOR_INFRARED], 0.88)
        self.assertAlmostEqual(self.simulator.sensor_reliabilities[SENSOR_ULTRASONIC], 0.82)

    def test_traffic_scenario_generation(self):
        """Verify NORMAL, MODERATE, and HEAVY scenario queue synthesis."""
        for scenario in ("NORMAL", "MODERATE", "HEAVY"):
            self.simulator.set_scenario(scenario)
            readings = self.simulator.generate_multi_sensor_readings()
            for st in ALL_SENSOR_TYPES:
                for r in readings[st]:
                    self.assertGreaterEqual(r.count, 0)
                    self.assertLessEqual(r.count, MAX_VALID_QUEUE_LEN)

    # -------------------------------------------------------------------------
    # 2. Sensor Manager Ingestion & Cyber-Physical Bounds Checks
    # -------------------------------------------------------------------------

    def test_sensor_manager_range_validation(self):
        """Verify SensorManager rejects impossible negative or capacity-exceeding counts."""
        now = time.time()
        # Valid reading
        valid_r = SensorReading(
            sensor_type=SENSOR_INDUCTIVE_LOOP, direction=0, direction_name="North",
            count=10, raw_value=10.0, timestamp=now, frequency_hz=10.0, reliability=0.95
        )
        ok, reason = self.manager.validate_reading(valid_r, current_time=now)
        self.assertTrue(ok)
        self.assertEqual(reason, "VALID")

        # Negative count
        bad_negative = SensorReading(
            sensor_type=SENSOR_INDUCTIVE_LOOP, direction=0, direction_name="North",
            count=-5, raw_value=-5.0, timestamp=now, frequency_hz=10.0, reliability=0.95
        )
        ok, reason = self.manager.validate_reading(bad_negative, current_time=now)
        self.assertFalse(ok)
        self.assertIn("OUT_OF_BOUNDS", reason)

        # Exceeds max lane capacity (>50)
        bad_overflow = SensorReading(
            sensor_type=SENSOR_INDUCTIVE_LOOP, direction=0, direction_name="North",
            count=120, raw_value=120.0, timestamp=now, frequency_hz=10.0, reliability=0.95
        )
        ok, reason = self.manager.validate_reading(bad_overflow, current_time=now)
        self.assertFalse(ok)
        self.assertIn("CAPACITY_EXCEEDED", reason)

    def test_sensor_manager_stale_detection(self):
        """Verify SensorManager detects and drops telemetry older than 3.0 seconds."""
        now = time.time()
        stale_time = now - 5.0  # 5.0s old reading

        stale_r = SensorReading(
            sensor_type=SENSOR_INFRARED, direction=1, direction_name="East",
            count=8, raw_value=8.0, timestamp=stale_time, frequency_hz=5.0, reliability=0.88
        )
        ok, reason = self.manager.validate_reading(stale_r, current_time=now)
        self.assertFalse(ok)
        self.assertIn("STALE_TELEMETRY", reason)

    def test_sensor_disconnection_and_health_matrix(self):
        """Verify physical disconnection updates channel health and availability."""
        t_now = time.time()
        self.simulator.disconnect_sensor(SENSOR_ULTRASONIC, 2)  # Disconnect South Ultrasonic
        self.assertFalse(self.simulator.get_channel_health(SENSOR_ULTRASONIC, 2))

        readings = self.simulator.generate_multi_sensor_readings(current_time=t_now)
        self.manager.ingest_readings_batch(readings, current_time=t_now)

        matrix = self.manager.get_sensor_health_matrix(current_time=t_now)
        us_south = matrix["ultrasonic_south"]
        self.assertFalse(us_south["is_available"])
        self.assertEqual(us_south["health_status"], "OFFLINE")

        # South approach availability should be 2/3 = 0.67
        avail_south = self.manager.get_direction_availability(2, current_time=t_now)
        self.assertAlmostEqual(avail_south, 2.0 / 3.0, places=2)

    # -------------------------------------------------------------------------
    # 3. Sensor Fusion Engine Mechanics
    # -------------------------------------------------------------------------

    def test_weighted_fusion_avoids_double_counting(self):
        """
        Critical Verification: Fusing Camera (10), Loop (10), IR (9), US (11)
        must produce ~10 (convex combination), NEVER 40 (summation).
        """
        t_now = time.time()
        true_queue = 10

        # Ingest readings for North approach (direction 0)
        for st in ALL_SENSOR_TYPES:
            r = SensorReading(
                sensor_type=st, direction=0, direction_name="North",
                count=true_queue, raw_value=float(true_queue), timestamp=t_now,
                frequency_hz=10.0, reliability=0.90
            )
            self.manager.ingest_reading(r, current_time=t_now)

        res = self.fusion.fuse_direction(
            direction=0,
            sensor_manager=self.manager,
            camera_count=10,
            camera_reliability=0.92,
            camera_fresh=True,
            current_time=t_now
        )

        self.assertAlmostEqual(res.fused_count, 10, delta=1)
        self.assertNotEqual(res.fused_count, 40, "FAIL: Naive summation double-counted vehicles!")
        self.assertEqual(len(res.contributing_sources), 4)
        self.assertEqual(len(res.outlier_sources), 0)

    def test_outlier_and_conflicting_reading_detection(self):
        """Verify that a corrupted rogue sensor reading (+25 veh surge) is flagged and excluded."""
        t_now = time.time()

        # Normal readings around 8
        r_loop = SensorReading(sensor_type=SENSOR_INDUCTIVE_LOOP, direction=1, direction_name="East", count=8, raw_value=8.0, timestamp=t_now, frequency_hz=10.0, reliability=0.95)
        r_ir = SensorReading(sensor_type=SENSOR_INFRARED, direction=1, direction_name="East", count=8, raw_value=8.0, timestamp=t_now, frequency_hz=5.0, reliability=0.88)
        # Rogue Ultrasonic reading reporting 32 vehicles
        r_us_bad = SensorReading(sensor_type=SENSOR_ULTRASONIC, direction=1, direction_name="East", count=32, raw_value=32.0, timestamp=t_now, frequency_hz=2.0, reliability=0.82)

        self.manager.ingest_reading(r_loop, current_time=t_now)
        self.manager.ingest_reading(r_ir, current_time=t_now)
        self.manager.ingest_reading(r_us_bad, current_time=t_now)

        res = self.fusion.fuse_direction(
            direction=1,
            sensor_manager=self.manager,
            camera_count=8,
            camera_reliability=0.92,
            camera_fresh=True,
            current_time=t_now
        )

        self.assertIn(SENSOR_ULTRASONIC, res.outlier_sources, "Ultrasonic reading of 32 must be flagged as outlier")
        self.assertAlmostEqual(res.fused_count, 8, delta=1)

    def test_camera_disconnection_fallback(self):
        """Verify fusion seamlessly degrades to physical sensors when camera drops offline."""
        t_now = time.time()
        for st in ALL_SENSOR_TYPES:
            r = SensorReading(sensor_type=st, direction=3, direction_name="West", count=14, raw_value=14.0, timestamp=t_now, frequency_hz=5.0, reliability=0.90)
            self.manager.ingest_reading(r, current_time=t_now)

        # Camera is disconnected (None or camera_fresh=False)
        res = self.fusion.fuse_direction(
            direction=3,
            sensor_manager=self.manager,
            camera_count=None,
            camera_fresh=False,
            current_time=t_now
        )

        self.assertNotIn(SOURCE_CAMERA, res.contributing_sources)
        self.assertEqual(len(res.contributing_sources), 3)
        self.assertAlmostEqual(res.fused_count, 14, delta=1)

    def test_sensor_starvation_handling(self):
        """Verify fusion handles complete sensor starvation without crashing."""
        t_now = time.time()
        res = self.fusion.fuse_direction(
            direction=2,
            sensor_manager=self.manager,
            camera_count=None,
            camera_fresh=False,
            current_time=t_now
        )
        self.assertTrue(res.is_fallback)
        self.assertEqual(len(res.contributing_sources), 0)
        self.assertEqual(res.fused_count, 0)


if __name__ == "__main__":
    unittest.main()
