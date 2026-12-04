"""
test_digital_twin.py
--------------------
Stage 11: City-Level Traffic Digital Twin Automated Test Suite.

Validates:
 1. Graph topology initialization across Pune, Mumbai, Bengaluru, Delhi
 2. Macroscopic Greenshields speed-density propagation and congestion tiers
 3. Real-time telemetry synchronization (signal phase, queues, incidents)
 4. Replay snapshot capture and timeline scrubbing
 5. Overall city network health scoring
 6. SQLite database snapshot persistence and retrieval
"""

import unittest
import os
import time

from stage11_digital_twin.road_network_model import TwinIntersectionNode, TwinRoadEdge
from stage11_digital_twin.twin_sync_service import TwinSyncService
from stage11_digital_twin.digital_twin_replay import DigitalTwinReplayService
from stage11_digital_twin.digital_twin_engine import (
    DigitalTwinEngine,
    get_digital_twin_engine
)
from stage7_city_intelligence.traffic_database import TrafficDatabase

class TestStage11DigitalTwin(unittest.TestCase):

    def setUp(self):
        self.test_db_path = "test_stage11_temp.db"
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
        self.db = TrafficDatabase(db_path=self.test_db_path)
        self.engine = DigitalTwinEngine(db=self.db)

    def tearDown(self):
        if os.path.exists(self.test_db_path):
            try:
                os.remove(self.test_db_path)
            except Exception:
                pass

    def test_01_multi_city_graph_topologies(self):
        """Verify that Pune, Mumbai, Bengaluru, and Delhi topologies initialize with valid nodes and edges."""
        cities = ["pune", "mumbai", "bengaluru", "delhi"]
        for c in cities:
            net = self.engine.get_city_network(c)
            self.assertTrue(net["success"])
            self.assertEqual(net["city_id"], c)
            self.assertGreaterEqual(len(net["nodes"]), 3)
            self.assertGreaterEqual(len(net["edges"]), 4)
            self.assertGreaterEqual(net["overall_health_score"], 50.0)

    def test_02_greenshields_macroscopic_propagation(self):
        """Verify Greenshields speed-density dynamics on a directed corridor link."""
        edge = TwinRoadEdge(
            "test_e1", "node_a", "node_b", "Test Expressway",
            length_meters=1000.0, num_lanes=2, free_flow_speed_kmh=60.0, jam_density_vpk=100.0
        )

        # 1. Zero density -> Free-flow speed
        edge.update_macroscopic_state(observed_density_vpk=0.0)
        self.assertEqual(edge.current_speed_kmh, 60.0)
        self.assertEqual(edge.congestion_tier, "LOW")

        # 2. Moderate density (50% of jam density = 100 vpk across 2 lanes)
        edge.update_macroscopic_state(observed_density_vpk=100.0)
        self.assertEqual(edge.current_speed_kmh, 30.0)
        self.assertEqual(edge.congestion_tier, "MODERATE")

        # 3. Severe jam (90% of jam capacity)
        edge.update_macroscopic_state(observed_density_vpk=180.0)
        self.assertLessEqual(edge.current_speed_kmh, 10.0)
        self.assertEqual(edge.congestion_tier, "SEVERE")

    def test_03_telemetry_synchronization(self):
        """Verify syncing signal phases, queues, and provider speed telemetry into the twin."""
        sync_service = TwinSyncService()
        node = TwinIntersectionNode("node_test", "Test Chowk", "pune", 18.5, 73.8, num_approaches=4)

        sync_service.sync_node_telemetry(node, {
            "current_phase": "PHASE_EAST_WEST_PREEMPTION",
            "cycle_duration_sec": 75.0,
            "approach_queues": {"app_1": 18.0, "app_2": 4.0}
        })

        self.assertEqual(node.current_phase, "PHASE_EAST_WEST_PREEMPTION")
        self.assertEqual(node.cycle_duration_sec, 75.0)
        self.assertEqual(node.approach_queues["app_1"], 18.0)

        # Sync edge with live speed and incident
        edge = TwinRoadEdge("edge_test", "node_a", "node_b", "Main Corridor", 1000.0, 2, 50.0)
        sync_service.sync_edge_telemetry(edge, {
            "current_speed_kmh": 15.0,
            "free_flow_speed_kmh": 50.0
        }, active_incidents=[{"road_name": "Main Corridor", "type": "ROADWORK", "delay_sec": 180, "severity": "SEVERE"}])

        self.assertTrue(edge.has_incident)
        self.assertIn("ROADWORK", edge.incident_summary)
        self.assertLessEqual(edge.current_speed_kmh, 15.0)

    def test_04_timeline_replay_and_scrubbing(self):
        """Verify capturing consecutive snapshots and scrubbing backward along the timeline."""
        replay = DigitalTwinReplayService(max_frames=50)

        t0 = time.time() - 100
        for i in range(5):
            replay.capture_snapshot(
                "pune",
                network_state={"sample_frame": i},
                active_incidents=[],
                overall_health_score=100.0 - (i * 5),
                timestamp=t0 + (i * 20)
            )

        timeline = replay.get_timeline("pune")
        self.assertEqual(len(timeline), 5)

        # Seek to middle timestamp (t0 + 40s -> frame 2)
        closest = replay.get_snapshot_at("pune", target_time=t0 + 42)
        self.assertIsNotNone(closest)
        self.assertEqual(closest["network_state"]["sample_frame"], 2)

    def test_05_database_snapshot_persistence(self):
        """Verify storing digital twin snapshots into SQLite and retrieving chronologically."""
        state = self.engine.sync_network_state("pune")
        self.assertTrue(state["success"])

        # Check DB rows
        snapshots = self.db.get_digital_twin_snapshots("pune")
        self.assertGreaterEqual(len(snapshots), 1)
        snap = snapshots[0]
        self.assertEqual(snap["city_id"], "pune")
        self.assertGreaterEqual(snap["nodes_count"], 3)
        self.assertGreaterEqual(snap["edges_count"], 4)

if __name__ == "__main__":
    unittest.main()
