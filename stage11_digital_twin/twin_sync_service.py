"""
stage11_digital_twin/twin_sync_service.py
-----------------------------------------
Stage 11: Real-Time Digital Twin Synchronization Service.

Synchronizes digital twin graph vertices (intersections) and edges (corridors)
with live multi-modal telemetry:
 - Computer vision vehicle counts & queue estimations
 - Induction loop sensor fusion observations
 - Live TomTom / Google Maps speed vectors and delay indices
 - Active traffic incident feeds
"""

import time
from typing import Dict, List, Any, Optional

from .road_network_model import TwinIntersectionNode, TwinRoadEdge

class TwinSyncService:
    """
    Ingests live telemetry and updates digital twin road network states in real time.
    """

    def sync_node_telemetry(
        self,
        node: TwinIntersectionNode,
        signal_state: Dict[str, Any]
    ):
        """
        Synchronizes an intersection vertex with current signal phase & queue states.
        """
        if not signal_state:
            return

        current_phase = signal_state.get("current_phase") or signal_state.get("phase")
        if current_phase:
            node.current_phase = str(current_phase)

        cycle_dur = signal_state.get("cycle_duration_sec") or signal_state.get("cycle_time")
        if cycle_dur:
            node.cycle_duration_sec = float(cycle_dur)

        # Update approach queues if present
        queues = signal_state.get("approach_queues") or signal_state.get("queues")
        if isinstance(queues, dict):
            for app_id, q_val in queues.items():
                node.approach_queues[app_id] = float(q_val)

    def sync_edge_telemetry(
        self,
        edge: TwinRoadEdge,
        traffic_provider_data: Dict[str, Any],
        active_incidents: Optional[List[Dict[str, Any]]] = None
    ):
        """
        Synchronizes a directional corridor edge with live speed, density, and incident data.
        """
        if not traffic_provider_data:
            return

        current_speed = traffic_provider_data.get("current_speed_kmh")
        free_speed = traffic_provider_data.get("free_flow_speed_kmh") or edge.free_flow_speed_kmh

        # Check incidents impacting this edge
        has_inc = False
        inc_summary = ""
        incident_factor = 1.0

        if active_incidents:
            for inc in active_incidents:
                # Correlate by corridor/road name or bounding distance
                road = inc.get("road_name", "").lower()
                if road and road in edge.road_name.lower():
                    has_inc = True
                    inc_summary = f"{inc.get('type', 'INCIDENT')} (+{inc.get('delay_sec', 120)}s delay)"
                    severity = inc.get("severity", "MODERATE")
                    if severity in ("SEVERE", "CRITICAL"):
                        incident_factor = 0.40  # 60% capacity loss
                    else:
                        incident_factor = 0.70  # 30% capacity loss
                    break

        edge.has_incident = has_inc
        edge.incident_summary = inc_summary

        if current_speed is not None:
            # Calibrate density from speed via Greenshields inverse:
            # v = v_f * (1 - k / k_j) => k = k_j * (1 - v / v_f)
            v_ratio = min(1.0, max(0.05, float(current_speed) / max(free_speed, 1.0)))
            derived_density = (edge.jam_density_vpk * edge.num_lanes) * (1.0 - v_ratio)
            edge.update_macroscopic_state(derived_density, incident_factor=incident_factor)
        else:
            # Update with nominal density
            edge.update_macroscopic_state(edge.current_density_vpk, incident_factor=incident_factor)
