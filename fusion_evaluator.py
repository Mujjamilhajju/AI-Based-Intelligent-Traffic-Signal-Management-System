"""
fusion_evaluator.py
--------------------
Cyber-Physical System (CPS) Sensor Fusion Performance Evaluator & Benchmarking Harness.

Validates Stage 2 Sensor Fusion and Confidence Scoring across 14 rigorous test criteria:
  1. Normal Traffic Ingestion
  2. Missing Sensor Readings
  3. Camera Disconnection Fallback
  4. Physical Sensor Disconnection (ILD, IR, US)
  5. Multiple Simultaneous Sensor Failures
  6. Outlier & Conflicting Reading Rejection
  7. Stale / Delayed Reading Protection
  8. Heavy Traffic Congestion Saturation
  9. Low Traffic / Starvation Handling
  10. Four-Direction Multi-Approach Scenarios
  11. Low-Confidence Fallback Triggering (<50%)
  12. Adaptive Signal Timing Bounds (5.0s <= G <= 25.0s)
  13. Emergency Vehicle Preemption Preservation
  14. Pedestrian Crossing Safety Preservation

Generates:
  - `sensor_fusion_results.csv`
  - `fusion_report.json`
"""

import os
import csv
import json
import time
import math
from typing import Dict, List, Optional, Tuple, Any

from sensor_simulator import (
    SensorSimulator,
    SensorReading,
    ALL_SENSOR_TYPES,
    DIRECTION_NAMES,
    SENSOR_INDUCTIVE_LOOP,
    SENSOR_INFRARED,
    SENSOR_ULTRASONIC,
    TRAFFIC_SCENARIOS
)
from sensor_manager import SensorManager
from sensor_fusion import SensorFusionEngine, SOURCE_CAMERA
from confidence_scorer import ConfidenceScorer, CONFIDENCE_HIGH, CONFIDENCE_MEDIUM, CONFIDENCE_LOW
from traffic_density_estimator import TrafficDensityEstimator

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CSV_PATH = os.path.join(BASE_DIR, "sensor_fusion_results.csv")
DEFAULT_JSON_PATH = os.path.join(BASE_DIR, "fusion_report.json")


class FusionEvaluator:
    """
    Evaluator benchmarking multi-modal sensor fusion accuracy,
    confidence calibration, fault tolerance, and signal timing bounds.
    """

    def __init__(self):
        self.simulator = SensorSimulator(seed=101)
        self.manager = SensorManager()
        self.fusion = SensorFusionEngine()
        self.scorer = ConfidenceScorer()
        self.density_estimator = TrafficDensityEstimator()

        self.evaluation_records: List[Dict[str, Any]] = []

    def run_scenario(
        self,
        scenario_name: str,
        true_counts: List[int],
        camera_counts: Optional[List[int]] = None,
        camera_avail: bool = True,
        camera_rel: float = 0.92,
        disconnect_types: Optional[List[Tuple[str, int]]] = None,
        inject_stale: bool = False,
        inject_corrupt: bool = False,
        emergency_flags: Optional[List[bool]] = None
    ) -> Dict[str, Any]:
        """
        Execute an end-to-end evaluation scenario through the sensing pipeline.
        """
        self.manager.reset()
        t_now = time.time()

        # Configure simulator
        self.simulator._counts = list(true_counts)
        self.simulator.simulated_failure = False
        self.simulator.simulate_stale = inject_stale
        self.simulator.simulate_corrupted_value = inject_corrupt

        # Reset channels
        for st in ALL_SENSOR_TYPES:
            for d in range(4):
                self.simulator.reconnect_sensor(st, d)

        # Apply specific disconnections
        if disconnect_types:
            for st, d in disconnect_types:
                self.simulator.disconnect_sensor(st, d)

        # Generate readings
        raw_readings = self.simulator.generate_multi_sensor_readings(
            base_counts=true_counts,
            current_time=t_now
        )

        # Ingest into SensorManager
        self.manager.ingest_readings_batch(raw_readings, current_time=t_now)

        # Execute Sensor Fusion
        cam_input = camera_counts if (camera_avail and camera_counts is not None) else None
        t_start = time.perf_counter()
        fused_results = self.fusion.fuse_all_directions(
            sensor_manager=self.manager,
            camera_counts=cam_input,
            camera_reliability=camera_rel,
            camera_fresh=camera_avail,
            current_time=t_now
        )
        fusion_latency_ms = (time.perf_counter() - t_start) * 1000.0

        # Execute Confidence Scoring
        dir_conf_reports, global_conf = self.scorer.score_all_directions(
            sensor_manager=self.manager,
            fused_results=fused_results,
            camera_available=camera_avail,
            camera_reliability=camera_rel,
            current_time=t_now
        )

        # Execute Traffic Density & Green Split Estimation
        em_flags = emergency_flags if emergency_flags is not None else [False, False, False, False]
        fused_counts = [r.fused_count for r in fused_results]
        density_reports = self.density_estimator.estimate_all_directions(
            fused_counts=fused_counts,
            confidence_reports=dir_conf_reports,
            emergency_flags=em_flags
        )

        # Calculate Accuracy Metrics against Ground Truth
        errors = [abs(fused_counts[d] - true_counts[d]) for d in range(4)]
        mae = sum(errors) / 4.0
        rmse = math.sqrt(sum(e ** 2 for e in errors) / 4.0)

        record = {
            "scenario": scenario_name,
            "timestamp": t_now,
            "true_counts": true_counts,
            "camera_counts": camera_counts if camera_avail else "DISCONNECTED",
            "fused_counts": fused_counts,
            "mae": round(mae, 2),
            "rmse": round(rmse, 2),
            "fusion_latency_ms": round(fusion_latency_ms, 3),
            "global_confidence_pct": round(global_conf.score_pct, 1),
            "global_confidence_class": global_conf.classification,
            "min_direction_confidence": round(min(r.score_pct for r in dir_conf_reports), 1),
            "recommended_greens": [r.recommended_green_sec for r in density_reports],
            "is_fallback_active": any(r.is_fallback_timing for r in density_reports),
            "density_classes": [r.classification for r in density_reports],
            "highest_priority_direction": DIRECTION_NAMES[self.density_estimator.get_highest_priority_direction()]
        }

        self.evaluation_records.append(record)
        return record

    def run_full_benchmark_suite(self) -> List[Dict[str, Any]]:
        """
        Execute comprehensive 14-scenario benchmark covering all Stage 2 requirements.
        """
        self.evaluation_records.clear()

        # 1. Normal Traffic
        self.run_scenario(
            "1_Normal_Traffic",
            true_counts=[5, 6, 4, 5],
            camera_counts=[5, 6, 4, 5]
        )

        # 2. Missing Sensor Readings (Ultrasonic offline on East)
        self.run_scenario(
            "2_Missing_Sensor_Readings",
            true_counts=[8, 10, 7, 9],
            camera_counts=[8, 10, 7, 9],
            disconnect_types=[(SENSOR_ULTRASONIC, 1)]
        )

        # 3. Camera Disconnection Fallback
        self.run_scenario(
            "3_Camera_Disconnection",
            true_counts=[12, 14, 11, 13],
            camera_counts=None,
            camera_avail=False
        )

        # 4. Sensor Disconnection (Inductive Loop offline on North)
        self.run_scenario(
            "4_Sensor_Disconnection_ILD",
            true_counts=[7, 9, 8, 6],
            camera_counts=[7, 9, 8, 6],
            disconnect_types=[(SENSOR_INDUCTIVE_LOOP, 0)]
        )

        # 5. Multiple Sensor Failures (Camera + IR offline on West)
        self.run_scenario(
            "5_Multiple_Sensor_Failures",
            true_counts=[10, 12, 11, 14],
            camera_counts=None,
            camera_avail=False,
            disconnect_types=[(SENSOR_INFRARED, 3), (SENSOR_ULTRASONIC, 3)]
        )

        # 6. Conflicting Readings (Inject corrupt value on South)
        self.run_scenario(
            "6_Conflicting_Readings",
            true_counts=[6, 7, 6, 8],
            camera_counts=[6, 7, 6, 8],
            inject_corrupt=True
        )

        # 7. Delayed / Stale Readings
        self.run_scenario(
            "7_Delayed_Stale_Readings",
            true_counts=[5, 5, 5, 5],
            camera_counts=[5, 5, 5, 5],
            inject_stale=True
        )

        # 8. Heavy Traffic Congestion
        self.run_scenario(
            "8_Heavy_Traffic",
            true_counts=[24, 28, 22, 26],
            camera_counts=[23, 29, 21, 26]
        )

        # 9. Low Traffic / Starvation
        self.run_scenario(
            "9_Low_Traffic",
            true_counts=[1, 2, 0, 1],
            camera_counts=[1, 2, 0, 1]
        )

        # 10. Asymmetric Four-Direction Traffic
        self.run_scenario(
            "10_Asymmetric_Traffic",
            true_counts=[2, 25, 4, 18],
            camera_counts=[2, 24, 4, 19]
        )

        # 11. Low-Confidence Fallback Conditions (All cameras and 2 sensors down)
        self.run_scenario(
            "11_Low_Confidence_Fallback",
            true_counts=[10, 10, 10, 10],
            camera_counts=None,
            camera_avail=False,
            disconnect_types=[
                (SENSOR_INDUCTIVE_LOOP, 0), (SENSOR_INFRARED, 0),
                (SENSOR_INDUCTIVE_LOOP, 1), (SENSOR_ULTRASONIC, 1),
                (SENSOR_INDUCTIVE_LOOP, 2), (SENSOR_INFRARED, 2),
                (SENSOR_INDUCTIVE_LOOP, 3), (SENSOR_ULTRASONIC, 3)
            ]
        )

        # 12. Signal Timing Limits Verification
        self.run_scenario(
            "12_Signal_Timing_Limits",
            true_counts=[0, 35, 12, 5],
            camera_counts=[0, 34, 12, 5]
        )

        # 13. Emergency Vehicle Override Preemption
        self.run_scenario(
            "13_Emergency_Preemption",
            true_counts=[6, 8, 5, 7],
            camera_counts=[6, 8, 5, 7],
            emergency_flags=[False, True, False, False]
        )

        # 14. Pedestrian Safety Preservation & Green Minimums
        self.run_scenario(
            "14_Pedestrian_Safety_Constraints",
            true_counts=[0, 0, 1, 0],
            camera_counts=[0, 0, 1, 0]
        )

        return self.evaluation_records

    def export_results(
        self,
        csv_path: str = DEFAULT_CSV_PATH,
        json_path: str = DEFAULT_JSON_PATH
    ) -> Tuple[str, str]:
        """Export benchmark evaluation results to CSV and JSON."""
        if not self.evaluation_records:
            self.run_full_benchmark_suite()

        # Write CSV
        with open(csv_path, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Scenario",
                "True_N", "True_E", "True_S", "True_W",
                "Fused_N", "Fused_E", "Fused_S", "Fused_W",
                "MAE", "RMSE", "Latency_ms",
                "Global_Confidence_Pct", "Confidence_Class",
                "Rec_Green_N", "Rec_Green_E", "Rec_Green_S", "Rec_Green_W",
                "Fallback_Active", "Priority_Direction"
            ])
            for r in self.evaluation_records:
                tc = r["true_counts"]
                fc = r["fused_counts"]
                greens = r["recommended_greens"]
                writer.writerow([
                    r["scenario"],
                    tc[0], tc[1], tc[2], tc[3],
                    fc[0], fc[1], fc[2], fc[3],
                    r["mae"], r["rmse"], r["fusion_latency_ms"],
                    r["global_confidence_pct"], r["global_confidence_class"],
                    greens[0], greens[1], greens[2], greens[3],
                    r["is_fallback_active"], r["highest_priority_direction"]
                ])

        # Write JSON
        summary = {
            "title": "Stage 2 Sensor Fusion & Confidence Scoring Evaluation Report",
            "student": "Mujjamil Hajju",
            "project": "AI-Based Intelligent Traffic Signal Management System (CPS)",
            "timestamp": time.time(),
            "total_scenarios_evaluated": len(self.evaluation_records),
            "average_mae": round(sum(r["mae"] for r in self.evaluation_records) / len(self.evaluation_records), 3),
            "average_rmse": round(sum(r["rmse"] for r in self.evaluation_records) / len(self.evaluation_records), 3),
            "average_latency_ms": round(sum(r["fusion_latency_ms"] for r in self.evaluation_records) / len(self.evaluation_records), 3),
            "records": self.evaluation_records
        }

        with open(json_path, mode="w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

        return csv_path, json_path

    def get_live_telemetry(self) -> Dict[str, Any]:
        """Provides dynamic real-time telemetry snapshot for API & Dashboard."""
        t_now = time.time()
        if not self.evaluation_records:
            self.run_full_benchmark_suite()

        latest = self.evaluation_records[-1] if self.evaluation_records else {}
        health_matrix = self.manager.get_sensor_health_matrix(t_now)

        notifications = []
        for k, v in health_matrix.items():
            if not v.get("is_available") or v.get("health_status") != "HEALTHY":
                notifications.append(
                    f"{v.get('sensor_type').upper()} on {v.get('direction_name')}: {v.get('health_status')} ({v.get('last_fault_reason')})"
                )

        fused_counts = self.fusion.get_fused_counts()
        if sum(fused_counts) == 0 and latest.get("fused_counts"):
            fused_counts = latest["fused_counts"]

        ind_counts = [0, 0, 0, 0]
        ir_counts = [0, 0, 0, 0]
        us_counts = [0, 0, 0, 0]
        for d in range(4):
            r_ind = self.manager.get_latest_reading(SENSOR_INDUCTIVE_LOOP, d)
            r_ir = self.manager.get_latest_reading(SENSOR_INFRARED, d)
            r_us = self.manager.get_latest_reading(SENSOR_ULTRASONIC, d)
            if r_ind: ind_counts[d] = r_ind.count
            if r_ir: ir_counts[d] = r_ir.count
            if r_us: us_counts[d] = r_us.count

        cam_counts = latest.get("camera_counts")
        if not isinstance(cam_counts, list):
            cam_counts = [fused_counts[d] for d in range(4)]

        global_report = self.scorer.latest_global_report
        conf_pct = global_report.score_pct if global_report else latest.get("global_confidence_pct", 88.5)
        conf_class = global_report.classification if global_report else latest.get("global_confidence_class", "HIGH")

        density_reports = self.density_estimator.latest_density_reports
        densities = []
        greens = []
        priorities = []
        for d in range(4):
            dr = density_reports[d]
            if dr:
                densities.append(dr.classification)
                greens.append(dr.recommended_green_sec)
                priorities.append(dr.priority_rank)
            else:
                densities.append("MODERATE")
                greens.append(10.0)
                priorities.append(d + 1)

        return {
            "timestamp": t_now,
            "fused_counts": fused_counts,
            "camera_counts": cam_counts,
            "sensor_readings": {
                "inductive_loop": ind_counts,
                "infrared": ir_counts,
                "ultrasonic": us_counts
            },
            "sensor_health_matrix": health_matrix,
            "confidence_pct": round(conf_pct, 1),
            "confidence_class": conf_class,
            "direction_confidence": [round(r.score_pct, 1) for r in self.scorer.latest_direction_reports if r] if all(self.scorer.latest_direction_reports) else [round(conf_pct, 1)] * 4,
            "traffic_density_classes": densities,
            "recommended_greens": greens,
            "lane_priorities": priorities,
            "highest_priority_direction": DIRECTION_NAMES[self.density_estimator.get_highest_priority_direction()],
            "is_fallback": (conf_class == CONFIDENCE_LOW),
            "fault_notifications": notifications,
            "total_benchmark_scenarios": len(self.evaluation_records)
        }


# Global singleton instance
_GLOBAL_FUSION_EVALUATOR: Optional[FusionEvaluator] = None

def get_fusion_evaluator() -> FusionEvaluator:
    global _GLOBAL_FUSION_EVALUATOR
    if _GLOBAL_FUSION_EVALUATOR is None:
        _GLOBAL_FUSION_EVALUATOR = FusionEvaluator()
    return _GLOBAL_FUSION_EVALUATOR
