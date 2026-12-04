"""
stage11_digital_twin/road_network_model.py
------------------------------------------
Stage 11: City-Level Digital Twin - Road Network Graph Model.

Represents the multi-intersection urban corridor network as a directed graph G = (V, E):
 - Vertices V: Intersections with signal controller state, cycle timing, and geo-coordinates.
 - Directed Edges E: Arterial links with length (m), lanes, free-flow speed (km/h),
   jam density k_j (veh/km), live density k, and Greenshields speed-density propagation:
       v(k) = v_f * (1 - k / k_j)
       flow q = k * v(k)
"""

from typing import Dict, List, Any, Optional

class TwinIntersectionNode:
    """Represents a virtual node in the city digital twin."""

    def __init__(
        self,
        node_id: str,
        name: str,
        city_id: str,
        lat: float,
        lng: float,
        num_approaches: int = 4,
        current_phase: str = "NORTH_SOUTH_GREEN",
        cycle_duration_sec: float = 60.0
    ):
        self.node_id = node_id
        self.name = name
        self.city_id = city_id
        self.lat = lat
        self.lng = lng
        self.num_approaches = num_approaches
        self.current_phase = current_phase
        self.cycle_duration_sec = cycle_duration_sec
        self.approach_queues: Dict[str, float] = {
            f"app_{i+1}": 0.0 for i in range(num_approaches)
        }

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "name": self.name,
            "city_id": self.city_id,
            "lat": self.lat,
            "lng": self.lng,
            "num_approaches": self.num_approaches,
            "current_phase": self.current_phase,
            "cycle_duration_sec": self.cycle_duration_sec,
            "approach_queues": self.approach_queues
        }

class TwinRoadEdge:
    """Represents a directional arterial link connecting two intersections."""

    def __init__(
        self,
        edge_id: str,
        source_node_id: str,
        target_node_id: str,
        road_name: str,
        length_meters: float,
        num_lanes: int = 2,
        free_flow_speed_kmh: float = 50.0,
        jam_density_vpk: float = 120.0  # veh / km / lane
    ):
        self.edge_id = edge_id
        self.source_node_id = source_node_id
        self.target_node_id = target_node_id
        self.road_name = road_name
        self.length_meters = length_meters
        self.num_lanes = num_lanes
        self.free_flow_speed_kmh = free_flow_speed_kmh
        self.jam_density_vpk = jam_density_vpk

        # Dynamic telemetry state
        self.current_density_vpk = 15.0  # nominal light flow
        self.current_speed_kmh = free_flow_speed_kmh
        self.flow_vph = 600.0
        self.congestion_tier = "LOW"
        self.has_incident = False
        self.incident_summary = ""

    def update_macroscopic_state(self, observed_density_vpk: float, incident_factor: float = 1.0):
        """
        Updates link travel metrics using Greenshields macroscopic fundamental diagram:
            v = v_f * (1 - k / k_jam) * incident_factor
            q = k * v
        """
        self.current_density_vpk = max(0.0, min(self.jam_density_vpk * self.num_lanes, observed_density_vpk))
        density_ratio = self.current_density_vpk / max(self.jam_density_vpk * self.num_lanes, 1.0)

        # Greenshields speed calculation
        raw_speed = self.free_flow_speed_kmh * (1.0 - density_ratio) * incident_factor
        self.current_speed_kmh = max(5.0, round(raw_speed, 1))

        # Flow q = k * v (veh/km * km/h = veh/hr)
        self.flow_vph = round(self.current_density_vpk * self.current_speed_kmh, 1)

        # Congestion classification
        speed_ratio = self.current_speed_kmh / self.free_flow_speed_kmh
        if speed_ratio >= 0.75:
            self.congestion_tier = "LOW"
        elif speed_ratio >= 0.50:
            self.congestion_tier = "MODERATE"
        elif speed_ratio >= 0.25:
            self.congestion_tier = "HIGH"
        else:
            self.congestion_tier = "SEVERE"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "edge_id": self.edge_id,
            "source_node_id": self.source_node_id,
            "target_node_id": self.target_node_id,
            "road_name": self.road_name,
            "length_meters": self.length_meters,
            "num_lanes": self.num_lanes,
            "free_flow_speed_kmh": self.free_flow_speed_kmh,
            "current_speed_kmh": self.current_speed_kmh,
            "current_density_vpk": round(self.current_density_vpk, 1),
            "flow_vph": self.flow_vph,
            "congestion_tier": self.congestion_tier,
            "has_incident": self.has_incident,
            "incident_summary": self.incident_summary
        }
