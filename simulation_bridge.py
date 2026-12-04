"""
simulation_bridge.py
---------------------
Thread-safe Bi-directional Telemetry & Control Bridge.
Synchronizes Python CPS Simulation (main.py) with the Enterprise Web Command Center (app.py / dashboard.html).

Capabilities:
  1. Real-time Telemetry Snapshot:
     - Signals (states, timers, active phase)
     - Traffic queues, arrival rates, densities per direction
     - System KPIs: avg wait time, 95th percentile, total processed, throughput
     - Explainable AI decision reason
     - CPS Fault Status: sensor health, stale telemetry, corrupted input, fallback mode
     - Emergency Manager: preemption state, transit delays, active requests
     - Pedestrian Manager: crosswalk states, walk countdowns
     - Computer Vision: live vs simulated fallback, FPS, inference latency, tracking count
     - Scenario Manager: active preset and determinism seed
  2. Command Injection Queue:
     - Remote control dispatch (mode toggle, emergency trigger, fault injection,
       scenario switch, pedestrian request) executed safely on simulation thread.
  3. JSON Serialization for REST / WebSocket consumption.
"""

import threading
import time
import json

class SimulationBridge:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super(SimulationBridge, cls).__new__(cls)
                cls._instance._init_bridge()
            return cls._instance

    def _init_bridge(self):
        self.state_lock = threading.Lock()
        self.command_queue = []
        self.command_lock = threading.Lock()
        self.last_update_time = 0.0
        self.is_backend_active = False

        # Baseline snapshot structure
        self.snapshot = {
            "timestamp": time.time(),
            "backend_online": False,
            "sim_time": 0.0,
            "mode": "Adaptive (CPS)",
            "speed": 1.0,
            "paused": False,
            "decision_reason": "System Initialized",
            "active_direction": 0,
            "active_phase": "GREEN",
            "signals": [
                {"direction": "North", "state": "GREEN", "time_remaining": 10.0},
                {"direction": "East", "state": "RED", "time_remaining": 0.0},
                {"direction": "South", "state": "RED", "time_remaining": 0.0},
                {"direction": "West", "state": "RED", "time_remaining": 0.0},
            ],
            "queues": [0, 0, 0, 0],
            "densities": [0.0, 0.0, 0.0, 0.0],
            "arrival_rates": [0.0, 0.0, 0.0, 0.0],
            "metrics": {
                "vehicles_processed": 0,
                "avg_wait_time": 0.0,
                "p95_wait_time": 0.0,
                "signal_changes": 0,
                "processed_by_dir": [0, 0, 0, 0]
            },
            "cps_health": {
                "is_healthy": True,
                "fallback_active": False,
                "sensor_disconnection": False,
                "stale_telemetry": False,
                "corrupted_inputs": False,
                "active_fault_reason": "Nominal"
            },
            "emergency": {
                "active": False,
                "target_dir": None,
                "type": None,
                "status": "NONE",
                "total_served": 0,
                "avg_delay": 0.0
            },
            "pedestrian": {
                "preemption_active": False,
                "active_crossing_id": None,
                "crossings": [
                    {"id": 0, "name": "North Crosswalk", "state": "DONT_WALK", "countdown": 0.0},
                    {"id": 1, "name": "East Crosswalk", "state": "DONT_WALK", "countdown": 0.0},
                    {"id": 2, "name": "South Crosswalk", "state": "DONT_WALK", "countdown": 0.0},
                    {"id": 3, "name": "West Crosswalk", "state": "DONT_WALK", "countdown": 0.0},
                ]
            },
            "computer_vision": {
                "is_simulated": True,
                "status": "SIMULATED SENSOR DATA ACTIVE",
                "fps": 0.0,
                "latency_ms": 0.0,
                "dropped_frames": 0,
                "queue_estimates": [0, 0, 0, 0]
            },
            "scenario": {
                "name": "Normal Traffic",
                "seed": 42
            }
        }

    def publish_state(self, sim_time, controller, sensor, ped_manager, em_manager, cv_detector, scenario_mgr, paused=False):
        """Called by main simulation loop every tick to push fresh state."""
        dir_names = ["North", "East", "South", "West"]
        state_names = ["RED", "YELLOW", "GREEN"]

        with self.state_lock:
            self.last_update_time = time.time()
            self.is_backend_active = True

            # Signals
            signals_data = []
            for i, sig in enumerate(controller.signals):
                st_str = "RED"
                if sig.is_green:
                    st_str = "GREEN"
                elif sig.is_yellow:
                    st_str = "YELLOW"
                signals_data.append({
                    "direction": dir_names[i],
                    "state": st_str,
                    "time_remaining": round(sig.time_remaining, 1)
                })

            active_sig_str = "GREEN"
            if controller.signals[controller.active_dir].is_yellow:
                active_sig_str = "YELLOW"
            elif controller.signals[controller.active_dir].is_red:
                active_sig_str = "RED"

            # Emergency info
            em_active = controller.emergency_mode
            em_type = None
            em_status = "NONE"
            em_target = controller.emergency_target_dir
            if em_manager and em_manager.active_requests:
                req = em_manager.active_requests[0]
                em_active = True
                em_type = req.vehicle_type
                em_status = req.status
                em_target = req.direction

            # Pedestrian info
            ped_crossings_data = []
            if ped_manager:
                for c in ped_manager.crossings:
                    ped_crossings_data.append({
                        "id": c.id,
                        "name": c.name,
                        "state": c.state,
                        "countdown": round(c.countdown, 1)
                    })

            # CV info
            cv_perf = cv_detector.get_performance_info() if cv_detector else {}

            self.snapshot = {
                "timestamp": self.last_update_time,
                "backend_online": True,
                "sim_time": round(sim_time, 2),
                "mode": controller.mode,
                "speed": controller.speed_multiplier,
                "paused": paused,
                "decision_reason": controller.current_decision_reason,
                "active_direction": controller.active_dir,
                "active_phase": active_sig_str,
                "signals": signals_data,
                "queues": sensor.get_all_counts() if sensor else [0, 0, 0, 0],
                "densities": [round(d, 3) for d in sensor.get_all_densities()] if sensor else [0, 0, 0, 0],
                "arrival_rates": [round(r, 1) for r in controller.arrival_rates],
                "metrics": {
                    "vehicles_processed": sum(controller.vehicles_passed),
                    "avg_wait_time": round(controller.average_wait_time() if callable(controller.average_wait_time) else controller.average_wait_time, 1),
                    "p95_wait_time": round(controller.percentile_95_wait_time() if callable(controller.percentile_95_wait_time) else controller.percentile_95_wait_time, 1),
                    "signal_changes": controller.signal_changes,
                    "processed_by_dir": list(controller.vehicles_passed)
                },
                "cps_health": {
                    "is_healthy": sensor.is_healthy() if sensor else True,
                    "fallback_active": controller.fallback_active,
                    "sensor_disconnection": sensor.simulated_failure if sensor else False,
                    "stale_telemetry": sensor.stale_detected if sensor else False,
                    "corrupted_inputs": sensor.corrupted_detected if sensor else False,
                    "active_fault_reason": sensor.active_fault_reason if sensor else "Nominal"
                },
                "emergency": {
                    "active": em_active,
                    "target_dir": em_target,
                    "type": em_type,
                    "status": em_status,
                    "total_served": em_manager.total_emergencies_served if em_manager else 0,
                    "avg_delay": round(em_manager.average_emergency_delay() if callable(em_manager.average_emergency_delay) else em_manager.average_emergency_delay, 1) if em_manager else 0.0
                },
                "pedestrian": {
                    "preemption_active": controller.pedestrian_phase_active,
                    "active_crossing_id": ped_manager.active_crossing_id if ped_manager else None,
                    "crossings": ped_crossings_data
                },
                "computer_vision": {
                    "is_simulated": cv_perf.get("is_simulated", True),
                    "status": cv_perf.get("status", "SIMULATED SENSOR DATA ACTIVE"),
                    "fps": cv_perf.get("fps", 0.0),
                    "latency_ms": cv_perf.get("latency_ms", 0.0),
                    "dropped_frames": cv_perf.get("dropped_frames", 0),
                    "queue_estimates": cv_detector.get_queue_estimates() if cv_detector else [0, 0, 0, 0]
                },
                "scenario": {
                    "name": scenario_mgr.current_scenario_name if scenario_mgr else "Normal Traffic",
                    "seed": scenario_mgr.seed if scenario_mgr else 42
                }
            }

    def get_state(self):
        """Thread-safe state retrieval for HTTP GET /api/state."""
        with self.state_lock:
            # Check if backend went offline (> 3.0s without updates)
            if time.time() - self.last_update_time > 3.0:
                self.snapshot["backend_online"] = False
            return dict(self.snapshot)

    def queue_command(self, cmd_type, params=None):
        """Enqueue control action from REST API."""
        with self.command_lock:
            self.command_queue.append({
                "type": cmd_type,
                "params": params or {},
                "timestamp": time.time()
            })

    def pop_commands(self):
        """Drain command queue on simulation tick."""
        with self.command_lock:
            cmds = list(self.command_queue)
            self.command_queue.clear()
            return cmds

# Global accessor
def get_simulation_bridge():
    return SimulationBridge()
