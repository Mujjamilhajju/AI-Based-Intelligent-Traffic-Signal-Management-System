"""
test_stage5_faults.py
---------------------
Automated Safety & CPS Fault Recovery Test Suite for Stage 5.
Verifies:
  1. Sensor Disconnection Detection -> Immediate Fallback Activation.
  2. Stale Telemetry Detection -> Controller flags anomaly & prevents bad data decisions.
  3. Out-of-Range / Corrupted Input Detection -> Negative or >50 values caught immediately.
  4. Heartbeat-Gated Recovery -> Adaptive mode requires 3 consecutive valid cycles to restore.
"""

from sensor_simulator import SensorSimulator
import time
from traffic_controller import TrafficController, MODE_ADAPTIVE

def test_hardware_disconnection_fallback():
    sensor = SensorSimulator()
    ctrl = TrafficController(mode=MODE_ADAPTIVE)

    # Trigger hardware disconnection
    sensor.toggle_sensor_failure()
    sensor.camera_cv_active = False  # Disable CV redundant backup to test worst-case
    ctrl.update(0.5, sensor, sim_time=1.0)

    assert ctrl.fallback_active == True, "Controller must switch to fallback mode upon hardware sensor fault!"
    assert not sensor.is_healthy(), "Sensor status must be unhealthy!"
    print("  [PASS] Test 1: Hardware disconnection triggers immediate safe fallback.")

def test_stale_telemetry_detection():
    sensor = SensorSimulator()
    ctrl = TrafficController(mode=MODE_ADAPTIVE)

    # First do a normal update to establish baseline timestamp
    sensor.update([], current_sim_time=None)
    # Trigger stale telemetry freeze — forces last_update_timestamp into the past
    sensor.toggle_stale_telemetry()
    sensor.camera_cv_active = False
    # Use wall-clock time so the 10-second offset triggers stale detection
    sensor.update([], current_sim_time=None)
    ctrl.update(0.5, sensor, sim_time=time.time())

    assert sensor.stale_detected == True, "Stale telemetry must be flagged!"
    assert ctrl.fallback_active == True, "Stale telemetry must force safe fallback mode!"
    print(f"  [PASS] Test 2: Stale telemetry detected: '{sensor.active_fault_reason}'.")

def test_corrupted_input_bounds():
    sensor = SensorSimulator()
    ctrl = TrafficController(mode=MODE_ADAPTIVE)

    # Inject negative and impossible queues
    sensor.toggle_corrupted_inputs()
    sensor.update([])
    ctrl.update(0.5, sensor, sim_time=2.0)

    assert sensor.corrupted_detected == True, "Out-of-range sensor input must be caught!"
    assert not sensor.is_healthy()
    print(f"  [PASS] Test 3: Corrupted inputs blocked by CPS bounds check: '{sensor.active_fault_reason}'.")

def test_heartbeat_recovery_protocol():
    sensor = SensorSimulator()
    ctrl = TrafficController(mode=MODE_ADAPTIVE)

    # 1. Fault active
    sensor.simulated_failure = True
    sensor.camera_cv_active = False
    ctrl.update(0.5, sensor, sim_time=5.0)
    assert ctrl.fallback_active == True

    # 2. Clear fault -> Sensor healthy again
    sensor.simulated_failure = False
    sensor.camera_cv_active = True
    sensor.update([])

    # Tick 1: Heartbeat count = 1 -> Still in fallback
    ctrl.update(0.5, sensor, sim_time=6.0)
    assert ctrl.fallback_active == True

    # Tick 2: Heartbeat count = 2 -> Still in fallback
    ctrl.update(0.5, sensor, sim_time=7.0)
    assert ctrl.fallback_active == True

    # Tick 3: Heartbeat count = 3 -> Fallback cleared, Adaptive restored!
    ctrl.update(0.5, sensor, sim_time=8.0)
    assert ctrl.fallback_active == False, "Adaptive mode must restore only after 3 consecutive valid heartbeats!"
    print("  [PASS] Test 4: Heartbeat protocol verified (3 consecutive valid cycles required to restore).")

if __name__ == "__main__":
    print("=" * 65)
    print("  STAGE 5: CPS FAULT DETECTION & SAFE FALLBACK TEST SUITE")
    print("=" * 65)
    test_hardware_disconnection_fallback()
    test_stale_telemetry_detection()
    test_corrupted_input_bounds()
    test_heartbeat_recovery_protocol()
    print("=" * 65)
    print("  ALL STAGE 5 TESTS PASSED (100% SUCCESS)")
    print("=" * 65)
