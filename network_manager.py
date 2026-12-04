r"""
network_manager.py
-------------------
Arterial Corridor Coordination & Multi-Intersection Network Manager.
Upgrade 5: Evaluates and compares Independent (Decentralized) vs Coordinated (Green Wave) Signal Control.

Key Features:
  1. Arterial Corridor with 3 Sequential Intersections:
     - Intersection Alpha (Node 0)
     - Intersection Beta  (Node 1)
     - Intersection Gamma (Node 2)
  2. Realistic Physical Link Dynamics:
     - Configurable inter-node link distance (default 300m)
     - Design vehicle progression speed (default 50 km/h = 13.88 m/s)
     - Free-flow link travel time ($T_{link} = d / v \approx 21.6s$)
  3. Control Paradigms:
     - Independent Mode: Decentralized local adaptive control at each node.
     - Coordinated Mode: Common cycle arterial synchronization ("Green Wave")
       with calculated progression offsets ($\phi_i = (i \cdot T_{link}) \pmod C$).
  4. Corridor-Wide Performance Benchmarking:
     - Arterial Transit Delay (end-to-end trip time across corridor)
     - Total Corridor Stops (vehicles forced to stop at red lights)
     - Platoon Progression Ratio (% of vehicles traversing corridor with 0 stops)
     - Spillback Queue Avoidance Index
  5. Deterministic Multi-Seed Batch Experimentation & CSV Export.
"""

import time
import math
import random
import csv
from intersection_node import IntersectionNode, NodeVehicle, DIR_NORTH, DIR_EAST, DIR_SOUTH, DIR_WEST

NETWORK_MODE_INDEPENDENT = "Independent (Decentralized)"
NETWORK_MODE_COORDINATED = "Coordinated (Green Wave)"

class ArterialLink:
    """Represents a directional roadway connecting two adjacent intersection nodes."""
    def __init__(self, from_node, to_node, distance_m=300.0, speed_kmh=50.0):
        self.from_node = from_node
        self.to_node = to_node
        self.distance_m = distance_m
        self.speed_mps = (speed_kmh * 1000.0) / 3600.0  # ~13.88 m/s
        self.travel_time = self.distance_m / self.speed_mps  # ~21.6 seconds

        # Vehicles currently traveling along the link: [(vehicle, arrival_time)]
        self.in_transit = []

    def dispatch_vehicle(self, vehicle, current_sim_time):
        arrival_time = current_sim_time + self.travel_time
        vehicle.in_transit_to = self.to_node
        vehicle.transit_arrival_time = arrival_time
        self.in_transit.append((vehicle, arrival_time))

    def update(self, current_sim_time):
        """Release vehicles that have completed transit to the destination node."""
        arrived = []
        remaining = []
        for veh, arr_t in self.in_transit:
            if current_sim_time >= arr_t:
                arrived.append(veh)
            else:
                remaining.append((veh, arr_t))
        self.in_transit = remaining
        return arrived

    def reset(self):
        self.in_transit.clear()


class ArterialNetworkManager:
    """
    Corridor-level Cyber-Physical Controller.
    Oversees multi-intersection arterial progression, telemetry aggregation,
    and comparative benchmark evaluations.
    """
    def __init__(self, num_intersections=3, link_distance_m=300.0, design_speed_kmh=50.0,
                 mode=NETWORK_MODE_COORDINATED):
        self.num_nodes = num_intersections
        self.mode = mode
        self.link_distance_m = link_distance_m
        self.design_speed_kmh = design_speed_kmh

        # Common arterial coordination cycle
        self.cycle_time = 60.0  # seconds
        self.green_band = 25.0  # arterial green duration

        # Nodes: 0: Alpha, 1: Beta, 2: Gamma
        node_names = ["Alpha (West)", "Beta (Central)", "Gamma (East)"]
        self.nodes = [
            IntersectionNode(i, name=f"Junction {node_names[i]}")
            for i in range(self.num_nodes)
        ]

        # Arterial links connecting nodes along the corridor
        # Eastbound links: Node 0 -> Node 1, Node 1 -> Node 2
        self.eastbound_links = [
            ArterialLink(i, i + 1, distance_m=link_distance_m, speed_kmh=design_speed_kmh)
            for i in range(self.num_nodes - 1)
        ]
        # Westbound links: Node 2 -> Node 1, Node 1 -> Node 0
        self.westbound_links = [
            ArterialLink(i, i - 1, distance_m=link_distance_m, speed_kmh=design_speed_kmh)
            for i in range(self.num_nodes - 1, 0, -1)
        ]

        self.sim_time = 0.0
        self.vehicle_id_counter = 1

        # End-to-end completed corridor vehicles
        self.completed_corridor_trips = []

        # Inflow spawn rates (seconds per vehicle)
        self.arterial_spawn_rate = 3.5  # High demand on East-West arterial
        self.cross_spawn_rate = 7.0     # Moderate demand on North-South cross streets
        self._arterial_spawn_timer = 0.0
        self._cross_spawn_timers = [0.0] * self.num_nodes

    def set_mode(self, mode):
        self.mode = mode
        for node in self.nodes:
            if mode == NETWORK_MODE_INDEPENDENT:
                node.controller.set_mode("Adaptive (CPS)")
            else:
                node.controller.set_mode("Fixed-Time")

    def reset(self):
        self.sim_time = 0.0
        self.vehicle_id_counter = 1
        self.completed_corridor_trips.clear()
        self._arterial_spawn_timer = 0.0
        self._cross_spawn_timers = [0.0] * self.num_nodes
        for node in self.nodes:
            node.reset()
        for link in self.eastbound_links + self.westbound_links:
            link.reset()

    def update(self, dt):
        self.sim_time += dt

        # 1. Spawn arterial traffic at boundaries (Eastbound enters Node 0, Westbound enters Node 2)
        self._arterial_spawn_timer += dt
        if self._arterial_spawn_timer >= self.arterial_spawn_rate:
            self._arterial_spawn_timer = 0.0
            # Eastbound trip entering Alpha
            v_eb = self.nodes[0].spawn_vehicle(self.vehicle_id_counter, DIR_EAST, self.sim_time)
            v_eb.corridor_entry_time = self.sim_time
            v_eb.corridor_target = self.num_nodes - 1
            self.vehicle_id_counter += 1

            # Westbound trip entering Gamma
            v_wb = self.nodes[self.num_nodes - 1].spawn_vehicle(self.vehicle_id_counter, DIR_WEST, self.sim_time)
            v_wb.corridor_entry_time = self.sim_time
            v_wb.corridor_target = 0
            self.vehicle_id_counter += 1

        # 2. Spawn localized cross-street traffic (North & South)
        for i in range(self.num_nodes):
            self._cross_spawn_timers[i] += dt
            if self._cross_spawn_timers[i] >= self.cross_spawn_rate:
                self._cross_spawn_timers[i] = 0.0
                self.nodes[i].spawn_vehicle(self.vehicle_id_counter, DIR_NORTH, self.sim_time)
                self.vehicle_id_counter += 1
                self.nodes[i].spawn_vehicle(self.vehicle_id_counter, DIR_SOUTH, self.sim_time)
                self.vehicle_id_counter += 1

        # 3. Compute Coordinated Phase Overrides if in COORDINATED Mode
        overrides = [None] * self.num_nodes
        if self.mode == NETWORK_MODE_COORDINATED:
            link_travel_t = self.eastbound_links[0].travel_time
            for i in range(self.num_nodes):
                # Green Wave Progression Offset: phi_i = i * link_travel_time
                offset = (i * link_travel_t) % self.cycle_time
                cycle_pos = (self.sim_time - offset) % self.cycle_time
                # Arterial Green Band
                is_arterial_green = (cycle_pos < self.green_band)
                overrides[i] = {
                    "target_dir": DIR_EAST,
                    "force_green": is_arterial_green
                }

        # 4. Update each Intersection Node
        discharged_by_node = {}
        for i in range(self.num_nodes):
            discharged = self.nodes[i].update(dt, self.sim_time, coordinated_phase_override=overrides[i])
            discharged_by_node[i] = discharged

        # 5. Route Discharged Arterial Vehicles into Inter-Node Links
        for i, discharged in discharged_by_node.items():
            for veh in discharged:
                # Eastbound progression
                if veh.direction == DIR_EAST and i < self.num_nodes - 1:
                    veh.stops += 1 if veh.wait_time > 2.0 else 0
                    self.eastbound_links[i].dispatch_vehicle(veh, self.sim_time)
                elif veh.direction == DIR_EAST and i == self.num_nodes - 1:
                    # Completed full corridor trip
                    veh.corridor_exit_time = self.sim_time
                    veh.corridor_total_delay = self.sim_time - getattr(veh, 'corridor_entry_time', self.sim_time)
                    self.completed_corridor_trips.append(veh)

                # Westbound progression
                elif veh.direction == DIR_WEST and i > 0:
                    veh.stops += 1 if veh.wait_time > 2.0 else 0
                    self.westbound_links[self.num_nodes - 1 - i].dispatch_vehicle(veh, self.sim_time)
                elif veh.direction == DIR_WEST and i == 0:
                    veh.corridor_exit_time = self.sim_time
                    veh.corridor_total_delay = self.sim_time - getattr(veh, 'corridor_entry_time', self.sim_time)
                    self.completed_corridor_trips.append(veh)

        # 6. Deliver arrived link vehicles to downstream intersection queues
        for link in self.eastbound_links:
            arrived = link.update(self.sim_time)
            for v in arrived:
                v.is_waiting = True
                v.wait_time = 0.0
                self.nodes[link.to_node].queues[DIR_EAST].append(v)

        for link in self.westbound_links:
            arrived = link.update(self.sim_time)
            for v in arrived:
                v.is_waiting = True
                v.wait_time = 0.0
                self.nodes[link.to_node].queues[DIR_WEST].append(v)

    # ── Analytics & KPI Telemetry ─────────────────────────────────────────────

    def get_corridor_metrics(self):
        """Aggregate high-level arterial performance indicators."""
        total_trips = len(self.completed_corridor_trips)
        if total_trips == 0:
            return {
                "completed_trips": 0,
                "mean_transit_delay_sec": 0.0,
                "median_delay_sec": 0.0,
                "p95_delay_sec": 0.0,
                "total_stops": 0,
                "mean_stops_per_vehicle": 0.0,
                "platoon_progression_pct": 0.0,
                "corridor_throughput_vph": 0.0,
                "spillback_incidents": sum(1 for n in self.nodes if n.spillback_occurred)
            }

        delays = [v.corridor_total_delay for v in self.completed_corridor_trips]
        stops = [v.stops for v in self.completed_corridor_trips]
        zero_stop_count = sum(1 for s in stops if s == 0)

        delays.sort()
        mean_delay = sum(delays) / total_trips
        med_delay = delays[total_trips // 2]
        p95_delay = delays[int(total_trips * 0.95)]
        total_stops = sum(stops)
        mean_stops = total_stops / total_trips
        platoon_pct = (zero_stop_count / total_trips) * 100.0
        vph = (total_trips / max(1.0, self.sim_time)) * 3600.0

        return {
            "completed_trips": total_trips,
            "mean_transit_delay_sec": round(mean_delay, 2),
            "median_delay_sec": round(med_delay, 2),
            "p95_delay_sec": round(p95_delay, 2),
            "total_stops": total_stops,
            "mean_stops_per_vehicle": round(mean_stops, 2),
            "platoon_progression_pct": round(platoon_pct, 1),
            "corridor_throughput_vph": round(vph, 1),
            "spillback_incidents": sum(1 for n in self.nodes if n.spillback_occurred)
        }

    # ── Research Comparative Benchmark ────────────────────────────────────────

    def run_benchmark_trial(self, mode, duration_sec=200.0, seed=42):
        """Run single deterministic trial for the specified control paradigm."""
        random.seed(seed)
        self.reset()
        self.set_mode(mode)

        dt = 0.5
        steps = int(duration_sec / dt)
        for _ in range(steps):
            self.update(dt)

        metrics = self.get_corridor_metrics()
        metrics["mode"] = mode
        metrics["seed"] = seed
        metrics["duration_sec"] = duration_sec
        return metrics

    def run_comparative_study(self, seeds=(101, 202, 303, 404, 505), duration_sec=180.0):
        """Execute paired evaluation across multiple seeds for both modes."""
        results = []
        for seed in seeds:
            m_ind = self.run_benchmark_trial(NETWORK_MODE_INDEPENDENT, duration_sec=duration_sec, seed=seed)
            m_coord = self.run_benchmark_trial(NETWORK_MODE_COORDINATED, duration_sec=duration_sec, seed=seed)
            results.append({
                "seed": seed,
                "independent": m_ind,
                "coordinated": m_coord
            })
        return results

    def export_comparative_csv(self, filename="corridor_benchmark_report.csv", study_results=None):
        """Generate academic CSV comparing Independent vs Coordinated arterial performance."""
        if study_results is None:
            study_results = self.run_comparative_study()

        with open(filename, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["# SMART TRAFFIC SIGNAL CONTROL - MULTI-INTERSECTION ARTERIAL BENCHMARK"])
            writer.writerow(["# Project: B.Tech Cyber-Physical Systems (Student: Mujjamil Hajju)"])
            writer.writerow(["# Corridor: 3 Intersections (300m Link, 50 km/h Design Speed)"])
            writer.writerow([])
            writer.writerow([
                "Seed", "Control_Mode", "Completed_Trips", "Mean_Transit_Delay_Sec",
                "P95_Delay_Sec", "Total_Stops", "Mean_Stops_Per_Veh", "Platoon_Progression_Pct",
                "Throughput_VPH"
            ])

            for row in study_results:
                seed = row["seed"]
                for mode_key in ["independent", "coordinated"]:
                    m = row[mode_key]
                    writer.writerow([
                        seed,
                        m["mode"],
                        m["completed_trips"],
                        m["mean_transit_delay_sec"],
                        m["p95_delay_sec"],
                        m["total_stops"],
                        m["mean_stops_per_vehicle"],
                        m["platoon_progression_pct"],
                        m["corridor_throughput_vph"]
                    ])

        print(f"[+] Multi-Intersection Corridor Benchmark exported to: {filename}")
        return filename
