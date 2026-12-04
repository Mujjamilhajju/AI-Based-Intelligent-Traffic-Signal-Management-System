"""
intersection_node.py
---------------------
Reusable Cyber-Physical System Intersection Node Model.
Encapsulates localized traffic signals, controller, sensor fusion, and vehicle queue dynamics.

Designed for multi-intersection arterial networks and corridor coordination.
"""

import time
import math
from traffic_signal import TrafficSignal, RED, YELLOW, GREEN
from traffic_controller import TrafficController, MODE_ADAPTIVE, MODE_FIXED
from sensor_simulator import SensorSimulator

DIR_NORTH = 0
DIR_EAST  = 1
DIR_SOUTH = 2
DIR_WEST  = 3
DIRECTION_NAMES = ["North", "East", "South", "West"]

class NodeVehicle:
    """Lightweight vehicle for network corridor simulation."""
    def __init__(self, veh_id, direction, origin_node, entry_time):
        self.id = veh_id
        self.direction = direction
        self.origin_node = origin_node
        self.entry_time = entry_time
        self.stops = 0
        self.is_waiting = True
        self.wait_time = 0.0
        self.cleared_time = None
        self.in_transit_to = None
        self.transit_arrival_time = None

class IntersectionNode:
    """
    Independent Intersection Subsystem.
    Manages local signal state machine, queues, and queue-clearing dynamics.
    """
    def __init__(self, node_id, name="Intersection", mode=MODE_ADAPTIVE):
        self.id = node_id
        self.name = name
        self.controller = TrafficController(mode=mode)
        self.sensor = SensorSimulator()

        # Approach queues: {0: [NodeVehicle...], 1: [...], 2: [...], 3: [...]}
        self.queues = {d: [] for d in range(4)}
        self.cleared_vehicles = []
        self.total_processed = 0

        # Physical lane capacity (spillback threshold)
        self.lane_capacity = 30
        self.spillback_occurred = False
        self._discharge_timers = [0.0] * 4

    def spawn_vehicle(self, veh_id, direction, sim_time):
        """Add vehicle to local approach queue."""
        if len(self.queues[direction]) >= self.lane_capacity:
            self.spillback_occurred = True
        v = NodeVehicle(veh_id, direction, self.id, sim_time)
        self.queues[direction].append(v)
        return v

    def update(self, dt, sim_time, coordinated_phase_override=None):
        """
        Step intersection physics:
        1. If coordinated_phase_override provided, enforce progression phase.
        2. Update controller & signal head transitions.
        3. Clear queued vehicles on GREEN.
        """
        # Update queue waiting times
        for d in range(4):
            for v in self.queues[d]:
                if v.is_waiting:
                    v.wait_time += dt

        # Update sensor queue counts
        self.sensor._counts = [len(self.queues[d]) for d in range(4)]
        self.sensor.update([])

        # Handle coordinated green-wave override if active
        if coordinated_phase_override is not None:
            target_dir = coordinated_phase_override.get("target_dir", DIR_EAST)
            force_green = coordinated_phase_override.get("force_green", False)
            if force_green:
                for d in range(4):
                    if d == target_dir:
                        self.controller.signals[d].set_green(5.0)
                    else:
                        self.controller.signals[d].set_red()
                self.controller.active_dir = target_dir
                self.controller.phase = GREEN
                self.controller.current_decision_reason = (
                    f"GREEN WAVE COORDINATION: Progression priority for {DIRECTION_NAMES[target_dir]}"
                )

        # Standard controller tick
        self.controller.update(dt, self.sensor, sim_time=sim_time)

        # Discharge vehicles when green
        discharged_this_tick = []
        for d in range(4):
            sig = self.controller.signals[d]
            if sig.is_green and self.queues[d]:
                self._discharge_timers[d] += dt
                # Saturation discharge headway: ~1.8 seconds per vehicle
                while self._discharge_timers[d] >= 1.8 and self.queues[d]:
                    self._discharge_timers[d] -= 1.8
                    v = self.queues[d].pop(0)
                    v.is_waiting = False
                    v.cleared_time = sim_time
                    self.cleared_vehicles.append(v)
                    self.total_processed += 1
                    discharged_this_tick.append(v)
                    self.controller.record_vehicle_passed(d, wait_time=v.wait_time)
            else:
                self._discharge_timers[d] = 0.0

        return discharged_this_tick

    def get_queue_length(self, direction):
        return len(self.queues[direction])

    def get_total_queue(self):
        return sum(len(self.queues[d]) for d in range(4))

    def reset(self):
        self.queues = {d: [] for d in range(4)}
        self.cleared_vehicles.clear()
        self.total_processed = 0
        self.spillback_occurred = False
        self._discharge_timers = [0.0] * 4
        self.controller = TrafficController(mode=self.controller.mode)
        self.sensor = SensorSimulator()
