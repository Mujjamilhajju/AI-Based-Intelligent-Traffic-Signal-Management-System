"""
stage10_what_if_simulation/what_if_simulator.py
-----------------------------------------------
Stage 10: What-If Scenario Simulator Facade.

Integrates:
 - ScenarioConfiguration: User setup & presets
 - ScenarioExecutor: Sandboxed discrete-event execution
 - AlgorithmComparator: Multi-algorithm benchmarking (Fixed vs Webster vs AI)
 - SimulationMetricsCalculator: Environmental & queue metrics
 - ExperimentManager: History & Before/After comparative analytics
"""

import time
from typing import Dict, List, Any, Optional

from .scenario_configuration import ScenarioConfiguration
from .scenario_executor import ScenarioExecutor
from .experiment_manager import ExperimentManager

class WhatIfSimulator:
    """
    High-level facade for executing what-if experiments, evaluating algorithm
    alternatives, and conducting before-and-after impact studies.
    """

    def __init__(self, db=None):
        self.executor = ScenarioExecutor()
        self.experiment_manager = ExperimentManager(db=db)
        self.db = db

    def get_preset_scenarios(self) -> List[Dict[str, Any]]:
        """Return available preset scenario configurations."""
        return ScenarioConfiguration.get_preset_scenarios()

    def run_experiment(
        self,
        scenario_params: Dict[str, Any],
        algorithms: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Execute an isolated multi-algorithm simulation experiment based on given parameters.
        """
        # Build configuration
        config = ScenarioConfiguration(
            scenario_type=scenario_params.get("scenario_type", "VOLUME_SURGE"),
            name=scenario_params.get("name", ""),
            city_id=scenario_params.get("city_id", "pune"),
            intersection_id=scenario_params.get("intersection_id", "pune_univ_circle"),
            duration_seconds=scenario_params.get("duration_seconds", 300),
            volume_multiplier=scenario_params.get("volume_multiplier", 1.0),
            closed_approaches=scenario_params.get("closed_approaches"),
            accident_approach=scenario_params.get("accident_approach"),
            accident_severity=scenario_params.get("accident_severity", 0.60),
            emergency_arrival_time_sec=scenario_params.get("emergency_arrival_time_sec"),
            camera_failure=scenario_params.get("camera_failure", False),
            sensor_failure=scenario_params.get("sensor_failure", False),
            network_latency_ms=scenario_params.get("network_latency_ms", 0),
            signal_malfunction=scenario_params.get("signal_malfunction", False),
            vehicle_mix=scenario_params.get("vehicle_mix")
        )

        target_algorithms = algorithms or config.algorithms_to_compare
        results_by_algo = {}

        # Run simulations across target algorithms with identical seed for parity
        seed = int(time.time()) % 100000
        for algo in target_algorithms:
            res = self.executor.run_simulation(config, algorithm_name=algo, seed=seed)
            results_by_algo[algo] = res

        # Record and generate before-and-after comparison
        exp_record = self.experiment_manager.record_experiment(config.to_dict(), results_by_algo)

        return {
            "success": True,
            "experiment": exp_record
        }

    def list_experiments(self, limit: int = 20) -> List[Dict[str, Any]]:
        """List past experiment runs."""
        return self.experiment_manager.list_experiments(limit=limit)

    def get_experiment_details(self, experiment_id: str) -> Dict[str, Any]:
        """Retrieve full details for an experiment by ID."""
        exp = self.experiment_manager.get_experiment(experiment_id)
        if not exp:
            return {"success": False, "error": f"Experiment '{experiment_id}' not found"}
        return {"success": True, "experiment": exp}

# Global Singleton Instance
_simulator_instance: Optional[WhatIfSimulator] = None

def get_what_if_simulator(db=None) -> WhatIfSimulator:
    global _simulator_instance
    if _simulator_instance is None:
        if db is None:
            try:
                from stage7_city_intelligence.traffic_database import TrafficDatabase
                db = TrafficDatabase()
            except Exception:
                db = None
        _simulator_instance = WhatIfSimulator(db=db)
    return _simulator_instance
