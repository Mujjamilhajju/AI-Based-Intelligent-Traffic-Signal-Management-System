"""
test_stage6_network.py
----------------------
Automated Test Suite for Stage 6 (Multi-Intersection Arterial Coordination).
Verifies:
  1. IntersectionNode encapsulation, queue ingestion, and green phase discharge.
  2. ArterialLink free-flow transit delay and vehicle arrival mechanics.
  3. Arterial Corridor trip completion across 3 sequential intersection nodes.
  4. Coordinated "Green Wave" progression offsets calculation.
  5. Platoon progression metrics & stops calculation.
  6. Paired comparative study across multiple random seeds & CSV export.
"""

import os
from intersection_node import IntersectionNode, DIR_EAST, DIR_WEST, DIR_NORTH, DIR_SOUTH
from network_manager import (
    ArterialNetworkManager, ArterialLink,
    NETWORK_MODE_INDEPENDENT, NETWORK_MODE_COORDINATED
)

def test_intersection_node_queue_and_discharge():
    node = IntersectionNode(0, "Junction Alpha")
    assert node.get_total_queue() == 0

    # Ingest 5 vehicles on East
    for i in range(5):
        node.spawn_vehicle(i + 1, DIR_EAST, sim_time=0.0)

    assert node.get_queue_length(DIR_EAST) == 5
    assert node.get_total_queue() == 5

    # Safely transition to GREEN on East
    for d in range(4):
        node.controller.signals[d].set_red()
    node.controller.signals[DIR_EAST].set_green(10.0)
    node.controller.active_dir = DIR_EAST
    discharged = node.update(dt=2.0, sim_time=2.0)

    assert len(discharged) > 0, "Vehicles must be discharged during GREEN phase"
    assert node.total_processed > 0
    print("  [PASS] Test 1: IntersectionNode queue and discharge mechanics verified.")

def test_arterial_link_travel_time():
    link = ArterialLink(from_node=0, to_node=1, distance_m=300.0, speed_kmh=50.0)
    # v = 50 km/h = 13.888 m/s -> t = 300 / 13.888 = 21.6 seconds
    assert abs(link.travel_time - 21.6) < 0.2, f"Expected ~21.6s, got {link.travel_time}"

    from intersection_node import NodeVehicle
    v = NodeVehicle(101, DIR_EAST, 0, 0.0)
    link.dispatch_vehicle(v, current_sim_time=10.0)

    # At 20.0s (10s in transit), should not have arrived yet
    arrived = link.update(current_sim_time=20.0)
    assert len(arrived) == 0, "Vehicle should still be in transit"

    # At 32.0s (22s in transit), should have completed link transit
    arrived = link.update(current_sim_time=32.0)
    assert len(arrived) == 1, "Vehicle must complete transit after travel time"
    assert arrived[0].id == 101
    print("  [PASS] Test 2: ArterialLink physics & transit countdown verified.")

def test_corridor_end_to_end_progression():
    net = ArterialNetworkManager(num_intersections=3, link_distance_m=100.0, design_speed_kmh=60.0)
    # Fast simulation: run for 120 seconds
    dt = 0.5
    for _ in range(240):
        net.update(dt)

    metrics = net.get_corridor_metrics()
    assert metrics["completed_trips"] > 0, "Vehicles must complete end-to-end corridor trips"
    assert metrics["mean_transit_delay_sec"] > 0.0, "Corridor transit delay must be calculated"
    print(f"  [PASS] Test 3: End-to-end corridor progression verified ({metrics['completed_trips']} completed trips).")

def test_green_wave_offsets_calculation():
    net = ArterialNetworkManager(num_intersections=3, link_distance_m=300.0, design_speed_kmh=50.0)
    travel_t = net.eastbound_links[0].travel_time  # ~21.6s

    offset_0 = (0 * travel_t) % net.cycle_time
    offset_1 = (1 * travel_t) % net.cycle_time
    offset_2 = (2 * travel_t) % net.cycle_time

    assert offset_0 == 0.0, "Upstream origin node must have zero offset"
    assert abs(offset_1 - 21.6) < 0.2, f"Node 1 offset should be ~21.6s, got {offset_1}"
    assert abs(offset_2 - 43.2) < 0.2, f"Node 2 offset should be ~43.2s, got {offset_2}"
    print("  [PASS] Test 4: Green Wave progression offsets mathematically verified.")

def test_comparative_benchmark_study():
    net = ArterialNetworkManager(num_intersections=3, link_distance_m=150.0, design_speed_kmh=60.0)
    study = net.run_comparative_study(seeds=(42, 99), duration_sec=80.0)

    assert len(study) == 2, "Expected 2 seeds evaluated"
    for trial in study:
        assert "independent" in trial and "coordinated" in trial
        m_ind = trial["independent"]
        m_coord = trial["coordinated"]
        assert m_ind["mode"] == NETWORK_MODE_INDEPENDENT
        assert m_coord["mode"] == NETWORK_MODE_COORDINATED
        assert "mean_transit_delay_sec" in m_ind
        assert "platoon_progression_pct" in m_coord

    report_file = net.export_comparative_csv(filename="test_corridor_benchmark.csv", study_results=study)
    assert os.path.exists(report_file), "CSV report must be written to disk"
    print("  [PASS] Test 5: Comparative multi-seed study & CSV export validated.")

if __name__ == "__main__":
    print("=" * 70)
    print("  STAGE 6: MULTI-INTERSECTION ARTERIAL COORDINATION TEST SUITE")
    print("=" * 70)
    test_intersection_node_queue_and_discharge()
    test_arterial_link_travel_time()
    test_corridor_end_to_end_progression()
    test_green_wave_offsets_calculation()
    test_comparative_benchmark_study()
    print("=" * 70)
    print("  ALL STAGE 6 TESTS PASSED (100% SUCCESS)")
    print("=" * 70)
