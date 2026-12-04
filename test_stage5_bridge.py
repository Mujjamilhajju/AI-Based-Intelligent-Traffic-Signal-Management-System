"""
test_stage5_bridge.py
---------------------
Automated Test Suite for Stage 5 (Unified Command Center & Telemetry Bridge).
Verifies:
  1. SimulationBridge singleton and thread-safe snapshot publishing.
  2. Telemetry completeness: signals, queues, XAI reason, metrics, CPS health, emergency.
  3. Command injection queue and retrieval (pop_commands).
  4. Gateway HTTP endpoint handling for /api/state, /api/health, and /api/control.
  5. Fallback behavior when simulation backend is disconnected.
"""

import time
import json
import threading
from http.server import HTTPServer

from simulation_bridge import SimulationBridge, get_simulation_bridge
from traffic_controller import TrafficController, MODE_ADAPTIVE, MODE_FIXED
from sensor_simulator import SensorSimulator
from emergency_manager import EmergencyManager
from pedestrian_manager import PedestrianManager
from scenario_manager import ScenarioManager
from cv_module import VisionDetector
from app import EnterpriseGatewayHandler

def test_bridge_singleton():
    b1 = get_simulation_bridge()
    b2 = get_simulation_bridge()
    assert b1 is b2, "SimulationBridge must be a strict singleton!"
    print("  [PASS] Test 1: SimulationBridge singleton verified.")

def test_publish_and_retrieve_state():
    bridge = get_simulation_bridge()
    ctrl = TrafficController(mode=MODE_ADAPTIVE)
    sensor = SensorSimulator()
    em = EmergencyManager()
    ped = PedestrianManager()
    scenario = ScenarioManager()
    cv = VisionDetector()

    sensor._counts = [6, 4, 8, 2]
    ctrl.update(0.5, sensor, sim_time=1.5)

    bridge.publish_state(
        sim_time=1.5,
        controller=ctrl,
        sensor=sensor,
        ped_manager=ped,
        em_manager=em,
        cv_detector=cv,
        scenario_mgr=scenario,
        paused=False
    )

    state = bridge.get_state()
    assert state["backend_online"] == True, "Backend must report online"
    assert state["sim_time"] == 1.5, "Sim time must match"
    assert state["queues"] == [6, 4, 8, 2], "Queues must match sensor"
    assert state["mode"] == MODE_ADAPTIVE, "Mode must match"
    assert len(state["signals"]) == 4, "Must contain all 4 directional signals"
    assert state["cps_health"]["is_healthy"] == True, "Health must be nominal"
    print("  [PASS] Test 2: Full telemetry snapshot published and validated.")

def test_command_queue():
    bridge = get_simulation_bridge()

    # Clear existing
    bridge.pop_commands()

    bridge.queue_command("dispatch_emergency", {"direction": 2})
    bridge.queue_command("toggle_mode")

    cmds = bridge.pop_commands()
    assert len(cmds) == 2, f"Expected 2 commands, got {len(cmds)}"
    assert cmds[0]["type"] == "dispatch_emergency"
    assert cmds[0]["params"]["direction"] == 2
    assert cmds[1]["type"] == "toggle_mode"

    # Queue should be empty after pop
    assert len(bridge.pop_commands()) == 0, "Queue must be empty after popping"
    print("  [PASS] Test 3: Command queueing and FIFO draining verified.")

def test_http_api_endpoints():
    bridge = get_simulation_bridge()
    ctrl = TrafficController(mode=MODE_FIXED)
    sensor = SensorSimulator()
    bridge.publish_state(10.0, ctrl, sensor, None, None, None, None, False)

    # Spin up test server on ephemeral port
    server = HTTPServer(("127.0.0.1", 0), EnterpriseGatewayHandler)
    port = server.server_port
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()

    import urllib.request
    base_url = f"http://127.0.0.1:{port}"

    try:
        # 1. Test GET /api/health
        with urllib.request.urlopen(f"{base_url}/api/health") as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode())
            assert data["status"] == "ONLINE"
            assert "backend_linked" in data
        print("  [PASS] Test 4: HTTP GET /api/health returns 200 OK.")

        # 2. Test GET /api/state
        with urllib.request.urlopen(f"{base_url}/api/state") as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode())
            assert data["backend_online"] == True
            assert data["mode"] == MODE_FIXED
        print("  [PASS] Test 5: HTTP GET /api/state returns live telemetry.")

        # 3. Test POST /api/control
        post_data = json.dumps({"action": "request_pedestrian", "params": {"direction": 1}}).encode()
        req = urllib.request.Request(f"{base_url}/api/control", data=post_data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req) as resp:
            assert resp.status == 200
            res_json = json.loads(resp.read().decode())
            assert res_json["success"] == True
            assert res_json["action"] == "request_pedestrian"

        # Verify command landed in queue
        cmds = bridge.pop_commands()
        assert any(c["type"] == "request_pedestrian" for c in cmds)
        print("  [PASS] Test 6: HTTP POST /api/control successfully enqueues action.")

    finally:
        server.shutdown()
        server.server_close()

def test_backend_offline_detection():
    bridge = get_simulation_bridge()
    # Force last update time to 5 seconds ago
    bridge.last_update_time = time.time() - 5.0
    state = bridge.get_state()
    assert state["backend_online"] == False, "Must declare backend offline if no updates for > 3s"
    print("  [PASS] Test 7: Backend heartbeat expiration properly marks backend offline.")

if __name__ == "__main__":
    print("=" * 70)
    print("  STAGE 5: UNIFIED COMMAND CENTER & API BRIDGE TEST SUITE")
    print("=" * 70)
    test_bridge_singleton()
    test_publish_and_retrieve_state()
    test_command_queue()
    test_http_api_endpoints()
    test_backend_offline_detection()
    print("=" * 70)
    print("  ALL STAGE 5 TESTS PASSED (100% SUCCESS)")
    print("=" * 70)
