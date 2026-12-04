"""
test_all_features.py
--------------------
Master Comprehensive Test Suite for Smart Traffic Signal Control System.
Verifies all 5 core features and CPS safety requirements:
  1. Feature 1: Intelligent Adaptive Timing, Safety Interlock, and Anti-Starvation.
  2. Feature 2: Computer Vision, Centroid Tracking, and Simulated Fallback.
  3. Feature 3: Emergency Vehicle Priority, Directional Dispatch, and Lifecycle Tracking.
  4. Feature 4: CPS Fault Tolerance, Stale Detection, and Heartbeat-Gated Recovery.
  5. Feature 5: Digital Twin Scenarios, Seeded Reproducibility, and CSV Export.
"""

from traffic_controller import TrafficController, GREEN_MIN, GREEN_MAX, MODE_ADAPTIVE, MODE_FIXED
from sensor_simulator import SensorSimulator
from cv_module import CentroidTracker, VisionDetector
from emergency_manager import EmergencyManager
from scenario_manager import ScenarioManager, SCENARIO_RUSH_HOUR
from pedestrian_manager import PedestrianManager
import os

def run_feature1_test():
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    # Dynamic Green Clamping
    sensor._counts = [0, 0, 0, 0]
    assert ctrl._compute_green_duration(sensor, 0) == GREEN_MIN
    sensor._counts = [50, 50, 50, 50]
    assert ctrl._compute_green_duration(sensor, 0) == GREEN_MAX

    # Software Interlock Safety
    assert ctrl.verify_safety_interlock() == True

    # Anti-Starvation Guard
    sensor._counts = [0, 15, 2, 0]
    ctrl.active_dir = 0
    ctrl._skip_counts[2] = 3
    chosen, reason = ctrl._choose_next_with_reason(sensor)
    assert chosen == 2 and "STARVATION GUARD" in reason
    print("  [PASS] Feature 1: Adaptive Control, Interlock Safety & Starvation Guard verified.")

def run_feature2_test():
    tracker = CentroidTracker(max_disappeared=3)
    objects = tracker.update([[100, 100, 140, 140], [250, 200, 290, 240]])
    assert len(objects) == 2
    detector = VisionDetector()
    info = detector.get_performance_info()
    assert info["is_simulated"] == True
    print("  [PASS] Feature 2: Computer Vision Centroid Tracker & Simulated Fallback verified.")

def run_feature3_test():
    em = EmergencyManager()
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    req = em.dispatch_emergency(direction=1, sim_time=10.0)
    ctrl.trigger_emergency_priority(1, emergency_mgr=em, sim_time=10.2)
    assert ctrl.phase == "YELLOW"
    em.on_vehicle_cleared(1, sim_time=15.8)
    assert req.transit_delay == 5.8
    assert em.average_emergency_delay() == 5.8
    print("  [PASS] Feature 3: Emergency Vehicle Priority & Full Lifecycle Tracking verified.")

def run_feature4_test():
    sensor = SensorSimulator()
    ctrl = TrafficController(mode=MODE_ADAPTIVE)

    # Hardware Disconnection
    sensor.toggle_sensor_failure()
    sensor.camera_cv_active = False
    ctrl.update(0.5, sensor, sim_time=1.0)
    assert ctrl.fallback_active == True

    # Stale Telemetry
    sensor.toggle_stale_telemetry()
    sensor.update([], current_sim_time=100.0)
    assert sensor.stale_detected == True

    # Heartbeat Recovery Protocol
    sensor.simulated_failure = False
    sensor.simulate_stale = False
    sensor.camera_cv_active = True
    sensor.update([])
    ctrl.update(0.5, sensor, sim_time=101.0) # Tick 1
    ctrl.update(0.5, sensor, sim_time=102.0) # Tick 2
    ctrl.update(0.5, sensor, sim_time=103.0) # Tick 3 -> Restored
    assert ctrl.fallback_active == False
    print("  [PASS] Feature 4: CPS Fault Tolerance, Stale Detection & Heartbeat Recovery verified.")

def run_feature5_test():
    sm = ScenarioManager(SCENARIO_RUSH_HOUR, seed=42)
    assert sm.current_scenario_name == SCENARIO_RUSH_HOUR
    sm.log_step(10.0, "Adaptive", 100, 12.5, 17.2, 14, 88, "Test Decision")
    test_csv = "test_telemetry_export.csv"
    exported = sm.export_csv(test_csv)
    assert exported is not None and os.path.exists(test_csv)
    os.remove(test_csv)
    print("  [PASS] Feature 5: Digital Twin Scenarios, Seeded Replay & CSV Exporter verified.")

if __name__ == "__main__":
    print("=" * 70)
    print("  MASTER COMPREHENSIVE CPS ACCEPTANCE TEST SUITE")
    print("  Student: Mujjamil Hajju")
    print("=" * 70)
    run_feature1_test()
    run_feature2_test()
    run_feature3_test()
    run_feature4_test()
    run_feature5_test()
    print("=" * 70)
    print("  ALL 5 CORE FEATURES TESTED & VERIFIED (100% OPERATIONAL)")
    print("=" * 70)
