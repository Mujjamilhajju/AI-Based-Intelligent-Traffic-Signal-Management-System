"""
stage11_digital_twin/digital_twin_engine.py
-------------------------------------------
Stage 11: City-Level Traffic Digital Twin Engine Facade.

Manages the virtual representation of multi-intersection urban road networks for:
 - Pune
 - Mumbai
 - Bengaluru
 - Delhi

Integrates:
 - Road network graph models (nodes and edges)
 - Real-time synchronization service
 - Timeline snapshot & scrubbing replay engine
"""

import time
from typing import Dict, List, Any, Optional

from .road_network_model import TwinIntersectionNode, TwinRoadEdge
from .twin_sync_service import TwinSyncService
from .digital_twin_replay import DigitalTwinReplayService

class DigitalTwinEngine:
    """
    Central Digital Twin Engine managing graph topology, live updates,
    and historical event replay across all supported cities.
    """

    def __init__(self, db=None):
        self.sync_service = TwinSyncService()
        self.replay_service = DigitalTwinReplayService(db=db)
        self.db = db

        # Network topology storage: city_id -> {"nodes": dict, "edges": dict}
        self._networks: Dict[str, Dict[str, Any]] = {}
        self._init_city_topologies()

    def _init_city_topologies(self):
        """Initializes realistic multi-intersection road network topologies for all cities."""

        # 1. PUNE ARTERIAL CORRIDOR NETWORK
        pune_nodes = [
            TwinIntersectionNode("pune_univ_circle", "University Circle", "pune", 18.5362, 73.8298, 4),
            TwinIntersectionNode("pune_shivajinagar", "Shivajinagar Junction", "pune", 18.5314, 73.8446, 4),
            TwinIntersectionNode("pune_sancheti", "Sancheti Hospital Chowk", "pune", 18.5284, 73.8512, 4),
            TwinIntersectionNode("pune_deccan", "Deccan Gymkhana", "pune", 18.5175, 73.8415, 4)
        ]
        pune_edges = [
            TwinRoadEdge("pune_e1", "pune_univ_circle", "pune_shivajinagar", "Ganeshkhind Road (Eastbound)", 1400.0, 3, 50.0),
            TwinRoadEdge("pune_e2", "pune_shivajinagar", "pune_univ_circle", "Ganeshkhind Road (Westbound)", 1400.0, 3, 50.0),
            TwinRoadEdge("pune_e3", "pune_shivajinagar", "pune_sancheti", "Old Pune-Mumbai Highway", 850.0, 3, 45.0),
            TwinRoadEdge("pune_e4", "pune_sancheti", "pune_shivajinagar", "Old Pune-Mumbai Highway (Rev)", 850.0, 3, 45.0),
            TwinRoadEdge("pune_e5", "pune_shivajinagar", "pune_deccan", "Fergusson College Road", 1600.0, 2, 40.0),
            TwinRoadEdge("pune_e6", "pune_deccan", "pune_shivajinagar", "Jangali Maharaj Road", 1600.0, 3, 45.0)
        ]
        self._networks["pune"] = {
            "nodes": {n.node_id: n for n in pune_nodes},
            "edges": {e.edge_id: e for e in pune_edges}
        }

        # 2. MUMBAI BKC & WEH NETWORK
        mumbai_nodes = [
            TwinIntersectionNode("mum_kalanagar", "Kalanagar Junction", "mumbai", 19.0600, 72.8480, 4),
            TwinIntersectionNode("mum_bkc_connector", "BKC Flyover Connector", "mumbai", 19.0655, 72.8610, 4),
            TwinIntersectionNode("mum_bkc_diamond", "Bharat Diamond Bourse", "mumbai", 19.0670, 72.8680, 4),
            TwinIntersectionNode("mum_bandra_stn", "Bandra East Station Link", "mumbai", 19.0580, 72.8420, 4)
        ]
        mumbai_edges = [
            TwinRoadEdge("mum_e1", "mum_kalanagar", "mum_bkc_connector", "BKC Main Road", 1200.0, 3, 55.0),
            TwinRoadEdge("mum_e2", "mum_bkc_connector", "mum_kalanagar", "BKC Main Road (Inbound)", 1200.0, 3, 55.0),
            TwinRoadEdge("mum_e3", "mum_bkc_connector", "mum_bkc_diamond", "Avenue 3 BKC", 900.0, 3, 45.0),
            TwinRoadEdge("mum_e4", "mum_bkc_diamond", "mum_bkc_connector", "Avenue 3 BKC (Rev)", 900.0, 3, 45.0),
            TwinRoadEdge("mum_e5", "mum_kalanagar", "mum_bandra_stn", "Western Express Link", 750.0, 3, 40.0)
        ]
        self._networks["mumbai"] = {
            "nodes": {n.node_id: n for n in mumbai_nodes},
            "edges": {e.edge_id: e for e in mumbai_edges}
        }

        # 3. BENGALURU ARTERIAL NETWORK
        blr_nodes = [
            TwinIntersectionNode("blr_silk_board", "Central Silk Board", "bengaluru", 12.9176, 77.6238, 4),
            TwinIntersectionNode("blr_hsr_layout", "HSR BDA Complex", "bengaluru", 12.9116, 77.6388, 4),
            TwinIntersectionNode("blr_koramangala", "Koramangala Sony World", "bengaluru", 12.9352, 77.6245, 4),
            TwinIntersectionNode("blr_ecity", "Electronic City Phase 1", "bengaluru", 12.8399, 77.6770, 4)
        ]
        blr_edges = [
            TwinRoadEdge("blr_e1", "blr_silk_board", "blr_hsr_layout", "Outer Ring Road (South)", 1800.0, 3, 45.0),
            TwinRoadEdge("blr_e2", "blr_hsr_layout", "blr_silk_board", "Outer Ring Road (North)", 1800.0, 3, 45.0),
            TwinRoadEdge("blr_e3", "blr_silk_board", "blr_koramangala", "Hosur Road (Inbound)", 2100.0, 3, 45.0),
            TwinRoadEdge("blr_e4", "blr_koramangala", "blr_silk_board", "Hosur Road (Outbound)", 2100.0, 3, 45.0),
            TwinRoadEdge("blr_e5", "blr_silk_board", "blr_ecity", "Elevated Tollway Expressway", 9500.0, 2, 70.0)
        ]
        self._networks["bengaluru"] = {
            "nodes": {n.node_id: n for n in blr_nodes},
            "edges": {e.edge_id: e for e in blr_edges}
        }

        # 4. DELHI URBAN NETWORK
        delhi_nodes = [
            TwinIntersectionNode("del_ito", "ITO Junction", "delhi", 28.6304, 77.2405, 4),
            TwinIntersectionNode("delhi_connaught", "Connaught Place Outer", "delhi", 28.6315, 77.2167, 4),
            TwinIntersectionNode("delhi_india_gate", "India Gate C-Hexagon", "delhi", 28.6129, 77.2295, 4),
            TwinIntersectionNode("delhi_ashram", "Ashram Chowk", "delhi", 28.5708, 77.2584, 4)
        ]
        delhi_edges = [
            TwinRoadEdge("del_e1", "del_ito", "delhi_connaught", "Barakhamba Road", 2200.0, 3, 50.0),
            TwinRoadEdge("del_e2", "delhi_connaught", "del_ito", "Barakhamba Road (Rev)", 2200.0, 3, 50.0),
            TwinRoadEdge("del_e3", "del_ito", "delhi_india_gate", "Tilak Marg", 1900.0, 3, 50.0),
            TwinRoadEdge("del_e4", "delhi_india_gate", "del_ito", "Tilak Marg (Rev)", 1900.0, 3, 50.0),
            TwinRoadEdge("del_e5", "delhi_india_gate", "delhi_ashram", "Mathura Road", 4800.0, 3, 55.0)
        ]
        self._networks["delhi"] = {
            "nodes": {n.node_id: n for n in delhi_nodes},
            "edges": {e.edge_id: e for e in delhi_edges}
        }

    def get_city_network(self, city_id: str) -> Dict[str, Any]:
        """
        Returns full graph representation (nodes, edges, metrics) for a city.
        """
        c_id = city_id.lower()
        if c_id not in self._networks:
            c_id = "pune"

        net = self._networks[c_id]
        nodes_list = [n.to_dict() for n in net["nodes"].values()]
        edges_list = [e.to_dict() for e in net["edges"].values()]

        # Compute overall health score
        health = self._calculate_health_score(net["edges"].values())

        return {
            "success": True,
            "city_id": c_id,
            "nodes": nodes_list,
            "edges": edges_list,
            "overall_health_score": health,
            "timestamp": time.time()
        }

    def sync_network_state(
        self,
        city_id: str,
        live_signal_states: Optional[Dict[str, Dict[str, Any]]] = None,
        traffic_speed_data: Optional[Dict[str, Dict[str, Any]]] = None,
        active_incidents: Optional[List[Dict[str, Any]]] = None
    ) -> Dict[str, Any]:
        """
        Synchronizes network graph with incoming live sensor and provider telemetry,
        and automatically captures a historical replay snapshot.
        """
        c_id = city_id.lower()
        if c_id not in self._networks:
            c_id = "pune"

        net = self._networks[c_id]

        # 1. Update Vertices (Intersections)
        if live_signal_states:
            for node_id, state in live_signal_states.items():
                if node_id in net["nodes"]:
                    self.sync_service.sync_node_telemetry(net["nodes"][node_id], state)

        # 2. Update Edges (Corridors)
        if traffic_speed_data:
            for edge_id, speed_data in traffic_speed_data.items():
                if edge_id in net["edges"]:
                    self.sync_service.sync_edge_telemetry(net["edges"][edge_id], speed_data, active_incidents)
        else:
            # Sync with incidents alone if no speed data provided
            for edge in net["edges"].values():
                self.sync_service.sync_edge_telemetry(edge, {}, active_incidents)

        current_state = self.get_city_network(c_id)

        # 3. Capture Snapshot for Timeline Replay
        self.replay_service.capture_snapshot(
            c_id,
            current_state,
            active_incidents=active_incidents or [],
            overall_health_score=current_state.get("overall_health_score", 100.0)
        )

        return current_state

    def capture_snapshot(self, city_id: str, active_incidents: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
        """Explicit snapshot trigger."""
        state = self.get_city_network(city_id)
        return self.replay_service.capture_snapshot(
            city_id,
            state,
            active_incidents=active_incidents or [],
            overall_health_score=state.get("overall_health_score", 100.0)
        )

    def get_replay_timeline(
        self,
        city_id: str,
        start_time: Optional[float] = None,
        end_time: Optional[float] = None,
        limit: int = 60
    ) -> Dict[str, Any]:
        """Retrieves timeline snapshots for historical scrubbing and event playback."""
        frames = self.replay_service.get_timeline(city_id, start_time=start_time, end_time=end_time, limit=limit)
        return {
            "success": True,
            "city_id": city_id,
            "frames_count": len(frames),
            "timeline": frames,
            "timestamp": time.time()
        }

    def _calculate_health_score(self, edges) -> float:
        """
        Calculates 0-100 city health score based on corridor congestion tiers and incidents.
        """
        score = 100.0
        for edge in edges:
            if edge.congestion_tier == "SEVERE":
                score -= 15.0
            elif edge.congestion_tier == "HIGH":
                score -= 8.0
            elif edge.congestion_tier == "MODERATE":
                score -= 3.0
            if edge.has_incident:
                score -= 10.0
        return max(10.0, min(100.0, round(score, 1)))

# Global Singleton Instance
_digital_twin_instance: Optional[DigitalTwinEngine] = None

def get_digital_twin_engine(db=None) -> DigitalTwinEngine:
    global _digital_twin_instance
    if _digital_twin_instance is None:
        if db is None:
            try:
                from stage7_city_intelligence.traffic_database import TrafficDatabase
                db = TrafficDatabase()
            except Exception:
                db = None
        _digital_twin_instance = DigitalTwinEngine(db=db)
    return _digital_twin_instance
