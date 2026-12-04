"""
stage10_what_if_simulation/experiment_manager.py
------------------------------------------------
Stage 10: Experiment Manager & Before/After Comparison.

Maintains experiment history, computes delta improvements between baseline
(Fixed-Time) and AI-Assisted control, and generates exportable report payloads.
"""

import uuid
import time
from typing import Dict, List, Any, Optional

class ExperimentManager:
    """
    Manages experiment executions, history records, and before-and-after KPI comparisons.
    """

    def __init__(self, db=None):
        self.db = db
        self._experiments: Dict[str, Dict[str, Any]] = {}

    def record_experiment(
        self,
        config_dict: Dict[str, Any],
        results_by_algorithm: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Record a multi-algorithm experiment run and calculate comparative improvements.
        """
        exp_id = f"EXP-{uuid.uuid4().hex[:8].upper()}"

        # Compute Before vs After Delta (Fixed-Time vs AI-Predictive)
        comparison = self._compute_comparison(results_by_algorithm)

        experiment_record = {
            "experiment_id": exp_id,
            "name": config_dict.get("name", "What-If Experiment"),
            "scenario_type": config_dict.get("scenario_type", "VOLUME_SURGE"),
            "city_id": config_dict.get("city_id", "pune"),
            "intersection_id": config_dict.get("intersection_id", "pune_univ_circle"),
            "duration_seconds": config_dict.get("duration_seconds", 300),
            "configuration": config_dict,
            "results": results_by_algorithm,
            "comparison": comparison,
            "created_at": time.time()
        }

        self._experiments[exp_id] = experiment_record

        # Persist to SQLite if DB available
        if self.db is not None:
            try:
                self._persist_experiment(experiment_record)
            except Exception as ex:
                print(f"[!] Warning persisting experiment to DB: {ex}")

        return experiment_record

    def get_experiment(self, experiment_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve a specific experiment record."""
        return self._experiments.get(experiment_id)

    def list_experiments(self, limit: int = 20) -> List[Dict[str, Any]]:
        """List past experiment runs sorted by most recent."""
        sorted_exps = sorted(self._experiments.values(), key=lambda x: x["created_at"], reverse=True)
        return sorted_exps[:limit]

    def _compute_comparison(self, results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculates percentage improvement of AI-Predictive over Fixed-Time baseline.
        """
        baseline = results.get("FIXED_TIME", {}).get("metrics", {})
        ai = results.get("AI_PREDICTIVE", {}).get("metrics", {}) or results.get("WEBSTER_ADAPTIVE", {}).get("metrics", {})

        if not baseline or not ai:
            return {"status": "INSUFFICIENT_DATA"}

        def pct_diff(base_val, new_val):
            if base_val <= 0:
                return 0.0
            return round(((base_val - new_val) / base_val) * 100.0, 1)

        wait_reduction = pct_diff(baseline.get("average_waiting_time_sec", 0), ai.get("average_waiting_time_sec", 0))
        queue_reduction = pct_diff(baseline.get("average_queue_length_veh", 0), ai.get("average_queue_length_veh", 0))
        fuel_saved = pct_diff(baseline.get("estimated_fuel_consumption_liters", 0), ai.get("estimated_fuel_consumption_liters", 0))
        emissions_saved = pct_diff(baseline.get("estimated_emissions_kg_co2", 0), ai.get("estimated_emissions_kg_co2", 0))

        throughput_gain = 0.0
        if baseline.get("vehicle_throughput_vph", 0) > 0:
            throughput_gain = round(
                ((ai.get("vehicle_throughput_vph", 0) - baseline.get("vehicle_throughput_vph", 0)) / baseline.get("vehicle_throughput_vph", 0)) * 100.0,
                1
            )

        return {
            "baseline_algorithm": "FIXED_TIME",
            "candidate_algorithm": "AI_PREDICTIVE",
            "wait_time_reduction_pct": wait_reduction,
            "queue_reduction_pct": queue_reduction,
            "fuel_consumption_reduction_pct": fuel_saved,
            "emissions_reduction_pct": emissions_saved,
            "throughput_increase_pct": throughput_gain,
            "verdict": "SUPERIOR_EFFICIENCY" if wait_reduction > 10.0 else "EQUIVALENT"
        }

    def _persist_experiment(self, exp: Dict[str, Any]):
        """Persist experiment and algorithm metrics into SQLite."""
        if hasattr(self.db, "record_simulation_experiment"):
            self.db.record_simulation_experiment(exp)
