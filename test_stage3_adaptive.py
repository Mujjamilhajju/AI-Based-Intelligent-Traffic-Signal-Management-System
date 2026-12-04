"""
test_stage3_adaptive.py
-----------------------
Automated Unit & Safety Interlock Test Suite for Stage 3.
Verifies:
  1. Minimum & Maximum Green Duration clamping (5.0s <= T_green <= 25.0s).
  2. Safety Interlock Matrix: Conflicting greens can NEVER be granted simultaneously.
  3. Starvation Prevention: Low-traffic direction is guaranteed service after <= 3 bypasses.
  4. Explainable AI Decision Reason strings are populated for all phase changes.
"""

from traffic_controller import TrafficController, GREEN_MIN, GREEN_MAX, MODE_ADAPTIVE, MODE_FIXED
from sensor_simulator import SensorSimulator

def test_adaptive_timing_clamping():
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    # Case A: Empty queues -> Should allocate minimum green (5.0s)
    sensor._counts = [0, 0, 0, 0]
    dur_min = ctrl._compute_green_duration(sensor, 0)
    assert dur_min == GREEN_MIN, f"Expected {GREEN_MIN}s for empty queue, got {dur_min}s"

    # Case B: Maximum queues -> Should clamp to maximum green (25.0s)
    sensor._counts = [50, 50, 50, 50]
    dur_max = ctrl._compute_green_duration(sensor, 0)
    assert dur_max == GREEN_MAX, f"Expected {GREEN_MAX}s for max queue, got {dur_max}s"
    print("  [PASS] Test 1: Timing Bounds Clamping verified [5.0s - 25.0s].")

def test_safety_interlock():
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    
    # State should be valid initially (only North is Green)
    assert ctrl.verify_safety_interlock() == True

    # Artificially force East to Green as well (North and East conflict)
    ctrl.signals[1].set_green(10.0)
    try:
        ctrl.verify_safety_interlock()
        assert False, "Interlock failure: Conflicting greens were not blocked!"
    except RuntimeError as e:
        print(f"  [PASS] Test 2: Software Interlock correctly blocked conflicting green ({e}).")

def test_starvation_prevention():
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    # East has heavy traffic (15 vehicles), South has light traffic (2 vehicles)
    sensor._counts = [0, 15, 2, 0]
    ctrl.active_dir = 0
    ctrl._skip_counts[2] = 3  # South has been skipped 3 consecutive times

    chosen, reason = ctrl._choose_next_with_reason(sensor)
    assert chosen == 2, f"Expected South (2) due to starvation guard, but got {chosen}"
    assert "STARVATION GUARD" in reason, f"Reason did not indicate starvation: {reason}"
    print(f"  [PASS] Test 3: Starvation Guard successfully prioritized South ({reason}).")

def test_decision_reason_logging():
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    assert ctrl.current_decision_reason != "", "Initial decision reason must not be empty"
    assert len(ctrl.transition_log) > 0, "Initial transition must be logged"
    print(f"  [PASS] Test 4: Decision logging active -> '{ctrl.current_decision_reason}'")

if __name__ == "__main__":
    print("=" * 65)
    print("  STAGE 3: ADAPTIVE CONTROL & SAFETY INTERLOCK TEST SUITE")
    print("=" * 65)
    test_adaptive_timing_clamping()
    test_safety_interlock()
    test_starvation_prevention()
    test_decision_reason_logging()
    print("=" * 65)
    print("  ALL STAGE 3 TESTS PASSED (100% SUCCESS)")
    print("=" * 65)
