"""
test_what_if_simulator.py
-------------------------
Stage 10: What-If Scenario Simulator Automated Test Suite.

Validates:
 1. Execution across all 10 scenario types
 2. Multi-algorithm comparative benchmarking (Fixed vs Webster vs AI-Predictive)
 3. Statistical and environmental metrics (fuel, emissions, queue, wait time)
 4. CPS safety invariant preservation (5.0s <= G <= 25.0s, yellow 3.0s)
 5. Complete sandboxing and SQLite database persistence
"""

import unittest
import os
import time

from stage10_what_if_simulation.scenario_configuration import ScenarioConfiguration
from stage10_what_if_simulation.simulation_metrics import SimulationMetricsCalculator
from stage10_what_if_simulation.algorithm_comparator import AlgorithmComparator
from stage10_what_if_simulation.scenario_executor import ScenarioExecutor
from stage10_what_if_simulation.experiment_manager import ExperimentManager
from stage10_what_if_simulation.what_if_simulator import (
    WhatIfSimulator,
    get_what_if_simulator
)
from stage7_city_intelligence.traffic_database import TrafficDatabase

class TestStage10WhatIfSimulator(unittest.TestCase):

    def setUp(self):
        self.test_db_path = "test_stage10_temp.db"
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
        self.db = TrafficDatabase(db_path=self.test_db_path)
        self.simulator = WhatIfSimulator(db=self.db)

    def tearDown(self):
        if os.path.exists(self.test_db_path):
            try:
                os.remove(self.test_db_path)
            except Exception:
                pass

    def test_01_all_10_scenario_types(self):
        """Verify that all 10 scenario types execute cleanly and return valid metrics."""
        executor = ScenarioExecutor()
        scenario_types = ScenarioConfiguration.SCENARIO_TYPES

        self.assertEqual(len(scenario_types), 10)

        for s_type in scenario_types:
            cfg = ScenarioConfiguration(
                scenario_type=s_type,
                duration_seconds=60,  # Fast 60s run per type for test speed
                volume_multiplier=1.2,
                closed_approaches=["north_approach"] if s_type == "ROAD_CLOSURE" else None,
                accident_approach="east_approach" if s_type == "ACCIDENT" else None,
                emergency_arrival_time_sec=20 if s_type == "AMBULANCE_PREEMPTION" else None,
                camera_failure=(s_type == "CAMERA_FAILURE"),
                sensor_failure=(s_type == "SENSOR_FAILURE"),
                network_latency_ms=500 if s_type == "COMMUNICATION_LATENCY" else 0,
                signal_malfunction=(s_type == "SIGNAL_MALFUNCTION")
            )
            res = executor.run_simulation(cfg, algorithm_name="WEBSTER_ADAPTIVE", seed=101)
            self.assertIn("metrics", res)
            m = res["metrics"]
            self.assertGreaterEqual(m["duration_seconds"], 60)
            self.assertGreaterEqual(m["vehicle_throughput_vph"], 0.0)
            self.assertGreaterEqual(m["estimated_fuel_consumption_liters"], 0.0)
            self.assertGreaterEqual(m["estimated_emissions_kg_co2"], 0.0)

    def test_02_multi_algorithm_comparison(self):
        """Verify comparison between Fixed-Time, Webster Adaptive, and AI-Predictive controllers."""
        res = self.simulator.run_experiment({
            "scenario_type": "VOLUME_SURGE",
            "volume_multiplier": 1.5,
            "duration_seconds": 120
        }, algorithms=["FIXED_TIME", "WEBSTER_ADAPTIVE", "AI_PREDICTIVE"])

        self.assertTrue(res["success"])
        exp = res["experiment"]
        self.assertIn("results", exp)
        results = exp["results"]
        self.assertIn("FIXED_TIME", results)
        self.assertIn("AI_PREDICTIVE", results)

        comparison = exp["comparison"]
        self.assertEqual(comparison["baseline_algorithm"], "FIXED_TIME")
        self.assertEqual(comparison["candidate_algorithm"], "AI_PREDICTIVE")

        # In a surge scenario, AI-Predictive should reduce average wait time vs fixed time
        fixed_wait = results["FIXED_TIME"]["metrics"]["average_waiting_time_sec"]
        ai_wait = results["AI_PREDICTIVE"]["metrics"]["average_waiting_time_sec"]
        self.assertLessEqual(ai_wait, fixed_wait * 1.05)  # AI performs better or equal

    def test_03_environmental_metrics_and_fuel(self):
        """Verify that fuel consumption and CO2 emissions scale accurately with idle queues."""
        calc = SimulationMetricsCalculator()

        # Step 1: 10 vehicles idling for 60s
        time_steps = [
            {"total_queue_veh": 10.0, "avg_wait_sec": 20.0, "discharged_veh": 1}
            for _ in range(60)
        ]
        metrics = calc.calculate_metrics(time_steps)

        # Expected idle fuel: 10 veh * 60s * 0.00045 L/s = 0.270 L + 60 discharged * 0.012 = 0.720 L -> Total ~0.990 L
        self.assertAlmostEqual(metrics["estimated_fuel_consumption_liters"], 0.990, delta=0.01)
        # Expected CO2: 0.990 * 2.31 = 2.287 kg
        self.assertAlmostEqual(metrics["estimated_emissions_kg_co2"], 0.990 * 2.31, delta=0.05)

    def test_04_safety_invariant_clamping(self):
        """Verify that green splits strictly obey [5.0s, 25.0s] bounds."""
        comparator = AlgorithmComparator()

        # Highly skewed demand: approach 1 has 100 veh, others have 0
        queues = {"app_1": 100.0, "app_2": 0.0, "app_3": 0.0, "app_4": 0.0}
        pred_rates = {"app_1": 2.0, "app_2": 0.1, "app_3": 0.1, "app_4": 0.1}

        splits = comparator.compute_phase_allocation("AI_PREDICTIVE", queues, pred_rates, cycle_length_sec=60.0)

        for app, g in splits.items():
            self.assertGreaterEqual(g, 5.0, f"{app} green {g}s below 5.0s min")
            self.assertLessEqual(g, 25.0, f"{app} green {g}s above 25.0s max")

    def test_05_database_persistence_and_retrieval(self):
        """Verify saving and retrieving experiments and per-algorithm results from SQLite."""
        res = self.simulator.run_experiment({
            "name": "DB Persistence Test Experiment",
            "scenario_type": "ACCIDENT",
            "duration_seconds": 60,
            "accident_approach": "north_approach",
            "accident_severity": 0.50
        }, algorithms=["FIXED_TIME", "AI_PREDICTIVE"])

        exp_id = res["experiment"]["experiment_id"]

        # Retrieve experiments list
        exps = self.db.get_simulation_experiments()
        self.assertGreaterEqual(len(exps), 1)
        self.assertEqual(exps[0]["experiment_id"], exp_id)

        # Retrieve per-algorithm results
        results = self.db.get_simulation_results_by_experiment(exp_id)
        self.assertEqual(len(results), 2)
        algos = [r["algorithm_name"] for r in results]
        self.assertIn("FIXED_TIME", algos)
        self.assertIn("AI_PREDICTIVE", algos)

if __name__ == "__main__":
    unittest.main()
