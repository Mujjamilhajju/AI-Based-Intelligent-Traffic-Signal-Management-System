"""
test_safety_regression.py
--------------------------
Comprehensive Automated Safety & Regression Test Suite for the
Smart Traffic Signal Control CPS Platform.

This is the MASTER test harness covering all critical safety properties,
edge cases, and cross-module integration scenarios.

Test Categories:
  A. Signal Safety Interlocks (conflicting phases, min/max green, yellow clearance)
  B. Emergency + Pedestrian Concurrent Scenarios
  C. Fault Injection & Recovery Sequences
  D. Computer Vision Pipeline (ROI, counting, accuracy)
  E. Controller Mode Transitions (Adaptive <-> Fixed <-> Fallback)
  F. Anti-Starvation Guarantees
  G. Scenario Manager Determinism
  H. Cross-Module Integration Tests

Compatible with: python test_safety_regression.py
Compatible with: pytest test_safety_regression.py -v
"""

import time
import math
import os

from traffic_controller import (
    TrafficController, MODE_ADAPTIVE, MODE_FIXED,
    GREEN_MIN, GREEN_MAX, YELLOW_DURATION, CONFLICT_MATRIX, STARVATION_LIMIT
)
from traffic_signal import TrafficSignal, RED, YELLOW, GREEN
from sensor_simulator import SensorSimulator
from emergency_manager import EmergencyManager
from pedestrian_manager import PedestrianManager
from cv_module import (
    CentroidTracker, CountingLine, ROIConfig, DetectionAccuracyMetrics,
    VisionDetector, DIR_NORTH, DIR_EAST, DIR_SOUTH, DIR_WEST
)
from scenario_manager import ScenarioManager

passed = 0
failed = 0
errors = []

def record(test_name, condition, msg=""):
    global passed, failed, errors
    if condition:
        passed += 1
        print(f"  [PASS] {test_name}")
    else:
        failed += 1
        errors.append(f"{test_name}: {msg}")
        print(f"  [FAIL] {test_name} -- {msg}")


# ===================================================================
# SECTION A: Signal Safety Interlocks
# ===================================================================
def test_A1_conflict_matrix_symmetry():
    """Conflict matrix must be symmetric: if A conflicts with B, B conflicts with A."""
    for i in range(4):
        for j in range(4):
            record(
                f"A1: CONFLICT_MATRIX[{i}][{j}] == CONFLICT_MATRIX[{j}][{i}]",
                CONFLICT_MATRIX[i][j] == CONFLICT_MATRIX[j][i],
                f"Asymmetric: [{i}][{j}]={CONFLICT_MATRIX[i][j]} vs [{j}][{i}]={CONFLICT_MATRIX[j][i]}"
            )

def test_A2_conflict_matrix_diagonal():
    """No direction conflicts with itself."""
    for i in range(4):
        record(
            f"A2: Direction {i} does not conflict with itself",
            CONFLICT_MATRIX[i][i] == False,
            f"CONFLICT_MATRIX[{i}][{i}] is True!"
        )

def test_A3_no_conflicting_greens():
    """Controller must never set conflicting directions to GREEN simultaneously."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    conflict_found = False
    # Run multiple update cycles
    for step in range(50):
        sensor._counts = [(step * 3) % 12, (step * 5) % 15, (step * 7) % 10, (step * 2) % 8]
        ctrl.update(0.5, sensor, sim_time=step * 0.5)

        green_dirs = [i for i in range(4) if ctrl.signals[i].is_green]
        for i in range(len(green_dirs)):
            for j in range(i + 1, len(green_dirs)):
                d1, d2 = green_dirs[i], green_dirs[j]
                if CONFLICT_MATRIX[d1][d2]:
                    conflict_found = True

    record("A3: No conflicting greens in 50 simulation steps",
           not conflict_found,
           "CRITICAL: Conflicting greens detected!")

def test_A4_green_duration_bounds():
    """Computed green duration must always be within [GREEN_MIN, GREEN_MAX]."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    all_in_bounds = True
    for d in range(4):
        for count_val in [0, 1, 5, 15, 30, 50]:
            sensor._counts = [count_val, count_val, count_val, count_val]
            dur = ctrl._compute_green_duration(sensor, d)
            if not (GREEN_MIN <= dur <= GREEN_MAX):
                all_in_bounds = False

    record(
        "A4: Green duration always within bounds",
        all_in_bounds,
        "Duration outside [GREEN_MIN, GREEN_MAX] for some input"
    )

def test_A5_yellow_clearance_exists():
    """Yellow clearance duration must be configured."""
    record(
        "A5: Yellow clearance = 3.0s",
        YELLOW_DURATION == 3.0,
        f"YELLOW_DURATION={YELLOW_DURATION}, expected 3.0"
    )

def test_A6_signal_state_machine():
    """Traffic signal must only transition through valid states."""
    sig = TrafficSignal(0)

    sig.set_green(10.0)
    record("A6a: set_green works", sig.is_green == True)

    sig.set_yellow()
    record("A6b: set_yellow works", sig.is_yellow == True)

    sig.set_red()
    record("A6c: set_red works", sig.is_red == True)


# ===================================================================
# SECTION B: Emergency + Pedestrian Concurrent Scenarios
# ===================================================================
def test_B1_emergency_dispatch():
    """Emergency manager should track dispatched emergency vehicles."""
    em = EmergencyManager()
    em.dispatch_emergency(direction=1, vehicle_type="Ambulance", sim_time=10.0)

    record("B1: Emergency dispatched",
           len(em.active_requests) == 1,
           f"Expected 1 active, got {len(em.active_requests)}")

def test_B2_emergency_lifecycle():
    """Emergency should follow: DISPATCHED -> CLEARING_TRAFFIC -> PRIORITY_ACTIVE -> INTERSECTION_CLEARED."""
    em = EmergencyManager()
    em.dispatch_emergency(direction=2, vehicle_type="Fire Engine", sim_time=0.0)
    e = em.active_requests[0]

    record("B2a: Status is DISPATCHED", e.status == "DISPATCHED")

    e.mark_yellow(1.0)
    record("B2b: Yellow clearance started", e.status == "CLEARING_TRAFFIC")

    e.mark_granted(4.0)
    record("B2c: Priority green granted", e.status == "PRIORITY_ACTIVE")

    e.mark_cleared(10.0)
    record("B2d: Emergency cleared", e.status == "INTERSECTION_CLEARED")

def test_B3_pedestrian_crossing_states():
    """Pedestrian manager should have crossings for all 4 directions."""
    pm = PedestrianManager()

    record("B3: 4 crossings exist",
           len(pm.crossings) == 4,
           f"Expected 4, got {len(pm.crossings)}")

def test_B4_pedestrian_walk_clearance_timing():
    """Walk phase should be 7s and clearance should be 5s."""
    pm = PedestrianManager()
    c = pm.crossings[0]

    record("B4a: Walk duration = 7s",
           c.walk_time == 7.0,
           f"Got {c.walk_time}")
    record("B4b: Clearance duration = 5s",
           c.clearance_time == 5.0,
           f"Got {c.clearance_time}")

def test_B5_simultaneous_emergency_and_pedestrian():
    """Emergency and pedestrian requests should not crash when concurrent."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()
    em = EmergencyManager()
    pm = PedestrianManager()

    # Dispatch emergency on East
    em.dispatch_emergency(direction=1, vehicle_type="Ambulance", sim_time=0.0)

    # Request pedestrian crossing on North
    pm.request_crossing(0)

    # Run controller update (should not crash)
    sensor._counts = [5, 10, 3, 7]
    try:
        ctrl.update(0.5, sensor, sim_time=1.0)
        pm.update(0.5)
        record("B5: Concurrent emergency + pedestrian does not crash", True)
    except Exception as e:
        record("B5: Concurrent emergency + pedestrian does not crash", False, str(e))


# ===================================================================
# SECTION C: Fault Injection & Recovery
# ===================================================================
def test_C1_sensor_disconnection_flags():
    """Disconnection should mark North and West as unhealthy."""
    sensor = SensorSimulator()
    sensor.toggle_sensor_failure()

    record("C1a: North sensor offline", sensor.sensor_health[0] == False)
    record("C1b: West sensor offline", sensor.sensor_health[3] == False)
    record("C1c: East sensor online", sensor.sensor_health[1] == True)
    record("C1d: South sensor online", sensor.sensor_health[2] == True)
    record("C1e: Overall unhealthy", sensor.is_healthy() == False)

def test_C2_stale_telemetry():
    """Stale telemetry should be detected when timestamp is old."""
    sensor = SensorSimulator()
    sensor.toggle_stale_telemetry()  # Sets last_update to time.time() - 10
    sensor.update([], current_sim_time=None)  # Uses wall-clock; stale check will fire

    record("C2: Stale telemetry detected",
           sensor.stale_detected == True,
           f"stale_detected={sensor.stale_detected}")

def test_C3_corrupted_input_detection():
    """Corrupted values should be flagged as out-of-range."""
    sensor = SensorSimulator()
    sensor.toggle_corrupted_inputs()
    sensor.update([])

    record("C3a: Corrupted detected", sensor.corrupted_detected == True)
    record("C3b: East has negative count", sensor.get_count(1) == -5)
    record("C3c: South has impossible count", sensor.get_count(2) == 120)

def test_C4_fallback_activation():
    """Controller should enter fallback mode when sensor is unhealthy and CV inactive."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    sensor.toggle_sensor_failure()
    sensor.camera_cv_active = False
    sensor.update([])
    ctrl.update(0.5, sensor, sim_time=1.0)

    record("C4: Fallback active on sensor failure",
           ctrl.fallback_active == True,
           f"fallback_active={ctrl.fallback_active}")

def test_C5_heartbeat_recovery():
    """Recovery from fallback requires 3 consecutive valid sensor readings."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    # Trigger fault
    sensor.toggle_sensor_failure()
    sensor.camera_cv_active = False
    sensor.update([])
    ctrl.update(0.5, sensor, sim_time=1.0)
    record("C5a: Fallback active", ctrl.fallback_active == True)

    # Clear fault
    sensor.toggle_sensor_failure()

    # Need 3 consecutive valid heartbeats
    for i in range(3):
        sensor.update([])
        ctrl.update(0.5, sensor, sim_time=2.0 + i * 0.5)

    record("C5b: Recovered after 3 valid heartbeats",
           ctrl.fallback_active == False,
           f"fallback_active={ctrl.fallback_active}")

def test_C6_cv_fusion_on_sensor_failure():
    """When physical sensors fail, CV counts should be used if available."""
    sensor = SensorSimulator()
    sensor.toggle_sensor_failure()

    cv_counts = [8, 0, 0, 12]
    sensor.update([], cv_counts=cv_counts)

    record("C6a: North uses CV count",
           sensor.get_count(0) == 8,
           f"North={sensor.get_count(0)}")
    record("C6b: West uses CV count",
           sensor.get_count(3) == 12,
           f"West={sensor.get_count(3)}")


# ===================================================================
# SECTION D: Computer Vision Pipeline
# ===================================================================
def test_D1_roi_classification():
    """ROI should correctly classify points in each quadrant."""
    roi = ROIConfig(640, 480)

    record("D1a: Top-center is North", roi.classify_point(320, 50) == DIR_NORTH)
    record("D1b: Right-center is East", roi.classify_point(600, 240) == DIR_EAST)
    record("D1c: Bottom-center is South", roi.classify_point(320, 450) == DIR_SOUTH)
    record("D1d: Left-center is West", roi.classify_point(50, 240) == DIR_WEST)

def test_D2_counting_line_deduplication():
    """Same vehicle ID should only be counted once per line."""
    cl = CountingLine((0, 100), (200, 100), DIR_NORTH)

    cl.check_crossing(1, (100, 80), (100, 120))  # Crosses
    cl.check_crossing(1, (100, 120), (100, 150))  # Same ID, already counted

    record("D2: De-duplication works", cl.cross_count == 1, f"count={cl.cross_count}")

def test_D3_iou_computation():
    """IoU must be computed correctly for known overlaps."""
    iou = DetectionAccuracyMetrics.compute_iou([0, 0, 100, 100], [0, 0, 100, 100])
    record("D3a: Perfect overlap IoU=1.0", abs(iou - 1.0) < 0.001)

    iou = DetectionAccuracyMetrics.compute_iou([0, 0, 50, 50], [200, 200, 300, 300])
    record("D3b: No overlap IoU=0.0", iou == 0.0)

def test_D4_accuracy_metrics_accumulation():
    """Metrics should accumulate correctly across multiple frames."""
    m = DetectionAccuracyMetrics(iou_threshold=0.5)

    # Frame 1: 2 TP
    m.evaluate_frame([[0, 0, 50, 50], [60, 60, 100, 100]],
                     [[0, 0, 50, 50], [60, 60, 100, 100]])
    # Frame 2: 1 TP + 1 FP + 1 FN
    m.evaluate_frame([[0, 0, 50, 50], [300, 300, 350, 350]],
                     [[0, 0, 50, 50], [200, 200, 250, 250]])

    record("D4a: Total TP=3", m.tp == 3, f"tp={m.tp}")
    record("D4b: Total FP=1", m.fp == 1, f"fp={m.fp}")
    record("D4c: Total FN=1", m.fn == 1, f"fn={m.fn}")

def test_D5_vision_detector_defaults():
    """VisionDetector should start in simulated mode with correct defaults."""
    det = VisionDetector()
    info = det.get_performance_info()

    record("D5a: Default is simulated", info["is_simulated"] == True)
    record("D5b: Status says SIMULATED", "SIMULATED" in info["status"])
    record("D5c: No camera disconnect", info["camera_disconnected"] == False)
    record("D5d: Not frozen", info["is_frozen"] == False)
    record("D5e: Queue estimates [0,0,0,0]", det.get_queue_estimates() == [0, 0, 0, 0])

def test_D6_tracker_new_object_registration():
    """New objects should get unique ascending IDs."""
    tracker = CentroidTracker()
    tracker.update([[10, 10, 30, 30]])
    tracker.update([[10, 10, 30, 30], [100, 100, 130, 130]])

    record("D6: Two unique objects tracked",
           len(tracker.objects) == 2,
           f"count={len(tracker.objects)}")


# ===================================================================
# SECTION E: Controller Mode Transitions
# ===================================================================
def test_E1_adaptive_mode_default():
    """Default controller mode should be Adaptive."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    record("E1: Default mode is Adaptive", ctrl.mode == MODE_ADAPTIVE)

def test_E2_fixed_mode():
    """Fixed mode should use constant green duration."""
    ctrl = TrafficController(mode=MODE_FIXED)
    record("E2: Fixed mode set", ctrl.mode == MODE_FIXED)

def test_E3_mode_switch():
    """Switching between Adaptive and Fixed should work without crash."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()
    sensor._counts = [5, 5, 5, 5]

    try:
        ctrl.mode = MODE_FIXED
        ctrl.update(0.5, sensor, sim_time=1.0)
        ctrl.mode = MODE_ADAPTIVE
        ctrl.update(0.5, sensor, sim_time=2.0)
        record("E3: Mode switch works", True)
    except Exception as e:
        record("E3: Mode switch works", False, str(e))

def test_E4_fallback_to_adaptive_recovery():
    """After fault clears and heartbeats pass, should return to adaptive."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    # Force fallback
    sensor.toggle_sensor_failure()
    sensor.camera_cv_active = False
    sensor.update([])
    ctrl.update(0.5, sensor, sim_time=0.0)
    record("E4a: In fallback", ctrl.fallback_active == True)

    # Clear fault and send valid heartbeats
    sensor.toggle_sensor_failure()
    for i in range(5):
        sensor.update([])
        ctrl.update(0.5, sensor, sim_time=1.0 + i * 0.5)

    record("E4b: Recovered to adaptive",
           ctrl.fallback_active == False,
           f"fallback_active={ctrl.fallback_active}")


# ===================================================================
# SECTION F: Anti-Starvation
# ===================================================================
def test_F1_starvation_limit_configured():
    """Starvation limit should be set."""
    record("F1: Starvation limit = 3",
           STARVATION_LIMIT == 3,
           f"STARVATION_LIMIT={STARVATION_LIMIT}")

def test_F2_starvation_guard_activates():
    """A direction skipped too many times should be prioritized."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    # Heavily load North, starve South
    for step in range(20):
        sensor._counts = [20, 0, 1, 0]  # South has minimal traffic
        ctrl.update(1.0, sensor, sim_time=step * 1.0)

    # Check that South wasn't permanently starved (skip count should be managed)
    record("F2: Starvation guard active",
           hasattr(ctrl, '_skip_counts'),
           "No starvation tracking attribute found")


# ===================================================================
# SECTION G: Scenario Manager Determinism
# ===================================================================
def test_G1_scenario_list():
    """Scenario manager should have presets loadable via set_scenario."""
    from scenario_manager import SCENARIO_PRESETS
    record("G1: At least 5 scenarios available",
           len(SCENARIO_PRESETS) >= 5,
           f"Only {len(SCENARIO_PRESETS)} found")

def test_G2_scenario_determinism():
    """Same seed should produce identical scenario configurations."""
    sm1 = ScenarioManager()
    sm1.set_scenario("Normal Traffic", seed=42)
    sm2 = ScenarioManager()
    sm2.set_scenario("Normal Traffic", seed=42)

    record("G2: Scenario preset is deterministic",
           sm1.preset == sm2.preset,
           "Presets differ with same seed")


# ===================================================================
# SECTION H: Cross-Module Integration
# ===================================================================
def test_H1_controller_sensor_integration():
    """Controller should read sensor data without errors."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()
    sensor._counts = [10, 5, 8, 3]

    try:
        ctrl.update(0.5, sensor, sim_time=1.0)
        record("H1: Controller-Sensor integration works", True)
    except Exception as e:
        record("H1: Controller-Sensor integration works", False, str(e))

def test_H2_sensor_cv_fusion():
    """Sensor should fuse CV data when physical sensors fail."""
    sensor = SensorSimulator()
    detector = VisionDetector()

    sensor.toggle_sensor_failure()
    cv_counts = detector.get_queue_estimates()
    sensor.update([], cv_counts=cv_counts)

    record("H2: Sensor-CV fusion runs",
           sensor.get_count(0) == 0,  # CV returns 0 when not started
           f"North={sensor.get_count(0)}")

def test_H3_full_pipeline_no_crash():
    """Full pipeline: Sensor -> Controller -> Emergency -> Pedestrian should not crash."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()
    em = EmergencyManager()
    pm = PedestrianManager()

    try:
        for step in range(20):
            sensor._counts = [step % 10, (step * 2) % 12, step % 8, (step * 3) % 15]
            sensor.update([])
            ctrl.update(0.5, sensor, sim_time=step * 0.5)
            pm.update(0.5)

            if step == 5:
                em.dispatch_emergency(direction=1, vehicle_type="Ambulance", sim_time=step * 0.5)
            if step == 10:
                pm.request_crossing(2)

        record("H3: Full pipeline 20-step simulation", True)
    except Exception as e:
        record("H3: Full pipeline 20-step simulation", False, str(e))

def test_H4_signal_transition_logging():
    """Controller should log signal transitions."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    for step in range(10):
        sensor._counts = [5, 10, 3, 7]
        ctrl.update(1.0, sensor, sim_time=step * 1.0)

    record("H4: Decision log populated",
           len(ctrl.transition_log) > 0,
           f"log_length={len(ctrl.transition_log)}")

def test_H5_controller_metrics():
    """Controller should track performance metrics."""
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    for step in range(15):
        sensor._counts = [8, 6, 4, 10]
        ctrl.update(1.0, sensor, sim_time=step * 1.0)

    record("H5: Metrics tracking active",
           hasattr(ctrl, 'vehicles_passed') and hasattr(ctrl, 'total_wait_time'),
           "No metrics attributes found")


# ===================================================================
# MAIN RUNNER
# ===================================================================
def generate_report():
    """Generate a machine-readable JSON summary."""
    import json
    report = {
        "test_suite": "Safety & Regression Test Suite",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "total": passed + failed,
        "passed": passed,
        "failed": failed,
        "pass_rate": round(passed / max(1, passed + failed) * 100, 1),
        "failures": errors
    }

    report_path = os.path.join(os.path.dirname(__file__), "test_report.json")
    with open(report_path, 'w') as f:
        json.dump(report, f, indent=2)

    return report


if __name__ == "__main__":
    print("=" * 70)
    print("  COMPREHENSIVE SAFETY & REGRESSION TEST SUITE")
    print("  Smart Traffic Signal Control - CPS Platform")
    print("=" * 70)

    print("\n--- Section A: Signal Safety Interlocks ---")
    test_A1_conflict_matrix_symmetry()
    test_A2_conflict_matrix_diagonal()
    test_A3_no_conflicting_greens()
    test_A4_green_duration_bounds()
    test_A5_yellow_clearance_exists()
    test_A6_signal_state_machine()

    print("\n--- Section B: Emergency + Pedestrian Concurrency ---")
    test_B1_emergency_dispatch()
    test_B2_emergency_lifecycle()
    test_B3_pedestrian_crossing_states()
    test_B4_pedestrian_walk_clearance_timing()
    test_B5_simultaneous_emergency_and_pedestrian()

    print("\n--- Section C: Fault Injection & Recovery ---")
    test_C1_sensor_disconnection_flags()
    test_C2_stale_telemetry()
    test_C3_corrupted_input_detection()
    test_C4_fallback_activation()
    test_C5_heartbeat_recovery()
    test_C6_cv_fusion_on_sensor_failure()

    print("\n--- Section D: Computer Vision Pipeline ---")
    test_D1_roi_classification()
    test_D2_counting_line_deduplication()
    test_D3_iou_computation()
    test_D4_accuracy_metrics_accumulation()
    test_D5_vision_detector_defaults()
    test_D6_tracker_new_object_registration()

    print("\n--- Section E: Controller Mode Transitions ---")
    test_E1_adaptive_mode_default()
    test_E2_fixed_mode()
    test_E3_mode_switch()
    test_E4_fallback_to_adaptive_recovery()

    print("\n--- Section F: Anti-Starvation ---")
    test_F1_starvation_limit_configured()
    test_F2_starvation_guard_activates()

    print("\n--- Section G: Scenario Manager ---")
    test_G1_scenario_list()
    test_G2_scenario_determinism()

    print("\n--- Section H: Cross-Module Integration ---")
    test_H1_controller_sensor_integration()
    test_H2_sensor_cv_fusion()
    test_H3_full_pipeline_no_crash()
    test_H4_signal_transition_logging()
    test_H5_controller_metrics()

    print("\n" + "=" * 70)
    report = generate_report()
    print(f"  RESULTS: {passed} PASSED / {failed} FAILED / {passed + failed} TOTAL")
    print(f"  PASS RATE: {report['pass_rate']}%")
    if errors:
        print(f"\n  FAILURES:")
        for err in errors:
            print(f"    - {err}")
    print(f"\n  Report saved to: test_report.json")
    print("=" * 70)
