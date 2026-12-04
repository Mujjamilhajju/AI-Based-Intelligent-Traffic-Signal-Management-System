"""
test_problem_recommendation.py
------------------------------
Stage 9: AI Traffic Problem Detection & Recommendation Engine Validation Suite.

Validates:
 1. Anomaly detection across all 10 problem categories
 2. Root cause analysis (confirmed vs suspected evidence)
 3. Safety-bounded recommendations (5.0s <= G <= 25.0s)
 4. Explainability and counterfactual justifications
 5. Operator approval / rejection / execution lifecycle
 6. SQLite database persistence and retrieval
"""

import unittest
import time
import os
import shutil

from stage9_traffic_recommendation.traffic_anomaly_engine import TrafficAnomalyEngine
from stage9_traffic_recommendation.root_cause_analyzer import RootCauseAnalyzer
from stage9_traffic_recommendation.recommendation_engine import RecommendationEngine
from stage9_traffic_recommendation.explainability_service import ExplainabilityService
from stage9_traffic_recommendation.traffic_problem_detector import (
    TrafficProblemDetector,
    get_traffic_problem_detector
)
from stage7_city_intelligence.traffic_database import TrafficDatabase

class TestStage9ProblemRecommendation(unittest.TestCase):

    def setUp(self):
        self.test_db_path = "test_stage9_temp.db"
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
        self.db = TrafficDatabase(db_path=self.test_db_path)
        self.detector = TrafficProblemDetector(db=self.db)

    def tearDown(self):
        if os.path.exists(self.test_db_path):
            try:
                os.remove(self.test_db_path)
            except Exception:
                pass

    def test_01_anomaly_detection_10_categories(self):
        """Verify each of the 10 anomaly categories is accurately flagged."""
        anomaly_engine = TrafficAnomalyEngine()

        # 1. UNUSUAL_CONGESTION
        d1 = anomaly_engine.detect_anomalies({
            "intersection_id": "pune_shivajinagar",
            "city_id": "pune",
            "delay_ratio": 2.6,
            "delay_zscore": 2.8
        })
        self.assertTrue(any(a["category"] == "UNUSUAL_CONGESTION" for a in d1))

        # 2. EXCESSIVE_QUEUE
        d2 = anomaly_engine.detect_anomalies({
            "intersection_id": "pune_shivajinagar",
            "approaches": [{"approach_id": "north_app", "queue_length_veh": 28, "capacity_veh": 30}]
        })
        self.assertTrue(any(a["category"] == "EXCESSIVE_QUEUE" for a in d2))

        # 3. UNBALANCED_TRAFFIC
        d3 = anomaly_engine.detect_anomalies({
            "intersection_id": "pune_shivajinagar",
            "approaches": [
                {"approach_id": "north_app", "vehicle_count": 42},
                {"approach_id": "south_app", "vehicle_count": 10}
            ]
        })
        self.assertTrue(any(a["category"] == "UNBALANCED_TRAFFIC" for a in d3))

        # 4. ABNORMAL_WAITING_TIME
        d4 = anomaly_engine.detect_anomalies({
            "intersection_id": "pune_shivajinagar",
            "cycle_duration_sec": 50.0,
            "approaches": [{"approach_id": "north_app", "waiting_time_sec": 105.0}]
        })
        self.assertTrue(any(a["category"] == "ABNORMAL_WAITING_TIME" for a in d4))

        # 5. SPEED_DEGRADATION
        d5 = anomaly_engine.detect_anomalies({
            "intersection_id": "pune_shivajinagar",
            "speed_info": {"current_speed_kmh": 12.0, "free_flow_speed_kmh": 50.0}
        })
        self.assertTrue(any(a["category"] == "SPEED_DEGRADATION" for a in d5))

        # 6. REPEATED_CONGESTION
        for _ in range(4):
            anomaly_engine.detect_anomalies({
                "intersection_id": "repeated_node",
                "congestion_tier": "SEVERE"
            })
        d6 = anomaly_engine.detect_anomalies({
            "intersection_id": "repeated_node",
            "congestion_tier": "SEVERE"
        })
        self.assertTrue(any(a["category"] == "REPEATED_CONGESTION" for a in d6))

        # 7. INCIDENT_RELATED
        d7 = anomaly_engine.detect_anomalies({
            "intersection_id": "pune_shivajinagar",
            "incidents": [{"id": "INC-99", "type": "ROAD_HAZARD", "severity": "SEVERE", "delay_sec": 240, "distance_m": 80}]
        })
        self.assertTrue(any(a["category"] == "INCIDENT_RELATED" for a in d7))

        # 8. SENSOR_INCONSISTENCY
        d8 = anomaly_engine.detect_anomalies({
            "intersection_id": "pune_shivajinagar",
            "sensor_data": {"cv_count": 50, "loop_count": 22}
        })
        self.assertTrue(any(a["category"] == "SENSOR_INCONSISTENCY" for a in d8))

        # 9. GREEN_WAVE_FAILURE
        d9 = anomaly_engine.detect_anomalies({
            "intersection_id": "pune_shivajinagar",
            "arterial_data": {"coordination_active": True, "platoon_stop_rate": 0.65, "phase_offset_error_sec": 14.5}
        })
        self.assertTrue(any(a["category"] == "GREEN_WAVE_FAILURE" for a in d9))

        # 10. UNEXPECTED_PATTERN
        d10 = anomaly_engine.detect_anomalies({
            "intersection_id": "pune_shivajinagar",
            "total_volume_vph": 2200,
            "forecast_data": {"predicted_volume_vph": 1100}
        })
        self.assertTrue(any(a["category"] == "UNEXPECTED_PATTERN" for a in d10))

    def test_02_root_cause_analysis(self):
        """Verify distinguishing between confirmed and suspected causes."""
        rca_engine = RootCauseAnalyzer()

        # Test incident-confirmed cause
        anomaly = {"category": "SPEED_DEGRADATION", "metrics": {"speed_degradation_pct": 70.0}}
        telemetry = {
            "incidents": [{"type": "COLLISION", "severity": "SEVERE", "delay_sec": 300}],
            "approaches": []
        }
        res = rca_engine.analyze_root_cause(anomaly, telemetry)
        self.assertTrue(len(res["confirmed_causes"]) > 0)
        self.assertIn("COLLISION", res["confirmed_causes"][0])
        self.assertGreaterEqual(res["confidence"], 0.90)

        # Test demand deficit cause
        anomaly_q = {"category": "EXCESSIVE_QUEUE", "approach_id": "north_app"}
        telemetry_q = {
            "cycle_duration_sec": 60.0,
            "approaches": [{
                "approach_id": "north_app",
                "allocated_green_s": 10.0,
                "arrival_rate_veh_sec": 0.5,  # 30 veh/cycle vs 5 veh discharge cap
                "queue_length_veh": 32
            }]
        }
        res_q = rca_engine.analyze_root_cause(anomaly_q, telemetry_q)
        self.assertTrue(len(res_q["confirmed_causes"]) > 0)
        self.assertIn("Arrival demand", res_q["confirmed_causes"][0])

    def test_03_safety_bounded_recommendations(self):
        """Verify signal timing recommendations never violate CPS invariants (5.0s <= G <= 25.0s)."""
        rec_engine = RecommendationEngine()

        # Test normal expansion
        problem = {
            "problem_id": "PRB-001",
            "category": "EXCESSIVE_QUEUE",
            "severity": "HIGH",
            "approach_id": "app_east",
            "root_cause": {"primary_cause": "Queue buildup", "confidence": 0.88, "evidence": []}
        }
        telemetry = {
            "approaches": [{"approach_id": "app_east", "allocated_green_s": 14.0}]
        }
        rec = rec_engine.generate_recommendation(problem, telemetry)
        params = rec["parameters"]
        self.assertGreaterEqual(params["recommended_green_s"], 5.0)
        self.assertLessEqual(params["recommended_green_s"], 25.0)

        # Test upper bound clamp when initial green is high (e.g. 23.0s)
        telemetry_high = {
            "approaches": [{"approach_id": "app_east", "allocated_green_s": 23.0}]
        }
        rec_clamped = rec_engine.generate_recommendation(problem, telemetry_high)
        self.assertEqual(rec_clamped["parameters"]["recommended_green_s"], 25.0)

    def test_04_explainability_and_audit(self):
        """Verify natural language reasoning, driving factors, and counterfactuals."""
        explainer = ExplainabilityService()
        problem = {
            "problem_id": "PRB-EX-1",
            "category": "EXCESSIVE_QUEUE",
            "severity": "HIGH",
            "summary": "Approach north_app queue 30 veh exceeds capacity limit",
            "metrics": {"queue_length_veh": 30, "capacity_veh": 35},
            "root_cause": {"primary_cause": "Arrival demand deficit", "confirmed_causes": ["Demand exceeds capacity"]}
        }
        rec = {
            "recommendation_id": "REC-EX-1",
            "action_type": "ADJUST_GREEN_SPLIT",
            "recommended_action": "Extend green duration on north_app",
            "parameters": {"recommended_green_s": 20.0}
        }
        exp = explainer.explain_recommendation(problem, rec)
        self.assertIn("justification", exp)
        self.assertIn("counterfactual", exp)
        self.assertTrue(exp["safety_audit"]["invariants_passed"])
        self.assertEqual(len(exp["safety_audit"]["violations"]), 0)

    def test_05_operator_lifecycle_and_db_persistence(self):
        """Test full detector workflow, operator lifecycle state transitions, and SQLite sync."""
        telemetry = {
            "intersection_id": "pune_station",
            "city_id": "pune",
            "approaches": [
                {"approach_id": "station_main", "queue_length_veh": 29, "capacity_veh": 30, "allocated_green_s": 12.0}
            ],
            "sensor_data": {"cv_count": 45, "loop_count": 18}
        }

        res = self.detector.analyze_intersection_telemetry(telemetry)
        self.assertTrue(res["success"])
        self.assertGreaterEqual(res["problems_detected_count"], 1)

        probs = self.detector.list_active_problems(city_id="pune")
        self.assertGreaterEqual(len(probs), 1)

        recs = self.detector.list_active_recommendations(status="PENDING")
        self.assertGreaterEqual(len(recs), 1)
        rec_id = recs[0]["recommendation_id"]

        # Operator Approves
        act_res = self.detector.act_on_recommendation(rec_id, "APPROVE", operator_notes="Approved by Chief Controller")
        self.assertTrue(act_res["success"])
        self.assertEqual(act_res["new_status"], "APPROVED")

        # Operator Executes
        act_res2 = self.detector.act_on_recommendation(rec_id, "EXECUTE", operator_notes="Phase adjustment executed in simulation")
        self.assertTrue(act_res2["success"])
        self.assertEqual(act_res2["new_status"], "EXECUTED")

        # Verify DB records
        db_probs = self.db.get_traffic_problems(city_id="pune")
        self.assertGreaterEqual(len(db_probs), 1)
        db_recs = self.db.get_traffic_recommendations(status="EXECUTED")
        self.assertGreaterEqual(len(db_recs), 1)

if __name__ == "__main__":
    unittest.main()
