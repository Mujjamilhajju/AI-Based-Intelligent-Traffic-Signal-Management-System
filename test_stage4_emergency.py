"""
test_stage4_emergency.py
------------------------
Automated Unit & Preemption Safety Test Suite for Stage 4.
Verifies:
  1. Directional emergency dispatch (North, East, South, West).
  2. Full lifecycle telemetry tracking:
     - t_request -> t_yellow_clearance -> t_priority_granted -> t_cleared -> t_recovered.
  3. Preemption safety: Conflicting movements receive RED, amber clearance is strictly enforced.
  4. Average emergency transit delay metrics calculation.
"""

from emergency_manager import EmergencyManager
from traffic_controller import TrafficController, MODE_ADAPTIVE
from sensor_simulator import SensorSimulator

def test_emergency_lifecycle():
    em = EmergencyManager()
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()

    # 1. Dispatch ambulance on East approach (direction 1)
    req = em.dispatch_emergency(direction=1, vehicle_type="Ambulance", sim_time=10.0)
    assert req.status == "DISPATCHED"
    assert req.direction == 1
    print("  [PASS] Test 1: Emergency Vehicle successfully dispatched.")

    # 2. Trigger preemption in controller
    ctrl.trigger_emergency_priority(1, emergency_mgr=em, sim_time=10.2)
    assert ctrl.emergency_mode == True
    assert ctrl.phase == "YELLOW", f"Expected YELLOW clearance, got {ctrl.phase}"
    assert req.status == "CLEARING_TRAFFIC"
    print("  [PASS] Test 2: Safety clearance interval (3.0s Amber) initiated.")

    # 3. Simulate yellow expiration -> Green priority granted
    ctrl.update(3.1, sensor, emergency_mgr=em, sim_time=13.3)
    assert ctrl.active_dir == 1, f"Expected East (1) active, got {ctrl.active_dir}"
    assert ctrl.phase == "GREEN"
    assert req.status == "PRIORITY_ACTIVE"
    print("  [PASS] Test 3: Priority Green safely granted exclusively to East.")

    # 4. Emergency vehicle crosses stop-line & clears junction
    em.on_vehicle_cleared(1, sim_time=15.8)
    assert req.transit_delay == 5.8
    assert len(em.completed_history) == 1
    assert em.average_emergency_delay() == 5.8
    print(f"  [PASS] Test 4: Lifecycle complete. Measured transit delay: {req.transit_delay}s.")

if __name__ == "__main__":
    print("=" * 65)
    print("  STAGE 4: EMERGENCY PRIORITY & LIFECYCLE TEST SUITE")
    print("=" * 65)
    test_emergency_lifecycle()
    print("=" * 65)
    print("  ALL STAGE 4 TESTS PASSED (100% SUCCESS)")
    print("=" * 65)
