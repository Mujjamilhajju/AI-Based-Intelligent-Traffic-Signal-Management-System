"""
stage9_traffic_recommendation/traffic_problem_detector.py
---------------------------------------------------------
Stage 9: AI Traffic Problem Detection & Recommendation Engine Facade.

Integrates:
 - TrafficAnomalyEngine: Statistical anomaly detection across 10 categories
 - RootCauseAnalyzer: Multi-modal diagnostic inference
 - RecommendationEngine: CPS safety-bounded mitigation plans
 - ExplainabilityService: Deterministic reasoning and audit layers
"""

import time
import uuid
from typing import Dict, List, Any, Optional

from .traffic_anomaly_engine import TrafficAnomalyEngine
from .root_cause_analyzer import RootCauseAnalyzer
from .recommendation_engine import RecommendationEngine
from .explainability_service import ExplainabilityService

class TrafficProblemDetector:
    """
    Unified manager for identifying traffic problems, performing root cause
    diagnostics, generating recommendations, and tracking operator approval lifecycles.
    """

    def __init__(self, db=None):
        self.anomaly_engine = TrafficAnomalyEngine()
        self.rca_engine = RootCauseAnalyzer()
        self.recommendation_engine = RecommendationEngine()
        self.explainability_service = ExplainabilityService()
        self.db = db

        # In-memory storage for active problems & recommendations
        self._active_problems: Dict[str, Dict[str, Any]] = {}
        self._active_recommendations: Dict[str, Dict[str, Any]] = {}

    def analyze_intersection_telemetry(
        self,
        telemetry_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Run end-to-end problem detection, root cause analysis, recommendation
        generation, and explainability for an intersection's live state.
        """
        inter_id = telemetry_data.get("intersection_id", "default_node")
        city_id = telemetry_data.get("city_id", "pune")

        # 1. Detect Anomalies
        raw_anomalies = self.anomaly_engine.detect_anomalies(telemetry_data)

        detected_problems = []
        generated_recommendations = []

        for anomaly in raw_anomalies:
            prob_id = f"PRB-{uuid.uuid4().hex[:8].upper()}"

            # 2. Root Cause Analysis
            rca = self.rca_engine.analyze_root_cause(anomaly, telemetry_data)

            problem = {
                "problem_id": prob_id,
                "city_id": city_id,
                "intersection_id": inter_id,
                "category": anomaly.get("category"),
                "severity": anomaly.get("severity"),
                "metrics": anomaly.get("metrics"),
                "summary": anomaly.get("summary"),
                "root_cause": rca,
                "status": "ACTIVE",
                "detected_at": time.time()
            }
            if "approach_id" in anomaly:
                problem["approach_id"] = anomaly["approach_id"]

            self._active_problems[prob_id] = problem
            detected_problems.append(problem)

            # 3. Generate Safety-Bounded Recommendation
            rec = self.recommendation_engine.generate_recommendation(problem, telemetry_data)
            rec_id = rec.get("recommendation_id")

            # 4. Explainability Layer
            explanation = self.explainability_service.explain_recommendation(problem, rec)
            rec["explanation"] = explanation

            self._active_recommendations[rec_id] = rec
            generated_recommendations.append(rec)

            # 5. Persist to SQLite if DB connected
            if self.db is not None:
                try:
                    self._persist_problem_and_recommendation(problem, rec)
                except Exception as ex:
                    print(f"[!] Warning persisting problem/recommendation to DB: {ex}")

        return {
            "success": True,
            "intersection_id": inter_id,
            "city_id": city_id,
            "problems_detected_count": len(detected_problems),
            "problems": detected_problems,
            "recommendations": generated_recommendations,
            "timestamp": time.time()
        }

    def list_active_problems(
        self,
        city_id: Optional[str] = None,
        severity: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """List active problems with optional city and severity filtering."""
        problems = list(self._active_problems.values())
        if city_id:
            problems = [p for p in problems if p.get("city_id") == city_id]
        if severity:
            problems = [p for p in problems if p.get("severity") == severity]
        return problems

    def list_active_recommendations(
        self,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """List recommendations with optional status filtering."""
        recs = list(self._active_recommendations.values())
        if status:
            recs = [r for r in recs if r.get("status") == status]
        return recs

    def act_on_recommendation(
        self,
        recommendation_id: str,
        action: str,  # APPROVE, REJECT, EXECUTE
        operator_notes: str = ""
    ) -> Dict[str, Any]:
        """
        Transition recommendation lifecycle state (PENDING -> APPROVED / REJECTED -> EXECUTED).
        """
        if recommendation_id not in self._active_recommendations:
            return {"success": False, "error": f"Recommendation '{recommendation_id}' not found"}

        rec = self._active_recommendations[recommendation_id]
        valid_actions = {
            "APPROVE": "APPROVED",
            "REJECT": "REJECTED",
            "EXECUTE": "EXECUTED"
        }

        action_upper = action.upper()
        if action_upper not in valid_actions:
            return {"success": False, "error": f"Invalid action '{action}'. Must be APPROVE, REJECT, or EXECUTE"}

        new_status = valid_actions[action_upper]
        rec["status"] = new_status
        rec["operator_notes"] = operator_notes
        rec["updated_at"] = time.time()

        # If executed, mark associated problem resolved
        prob_id = rec.get("problem_id")
        if new_status == "EXECUTED" and prob_id in self._active_problems:
            self._active_problems[prob_id]["status"] = "RESOLVED"
            self._active_problems[prob_id]["resolved_at"] = time.time()

        # Sync to DB
        if self.db is not None:
            try:
                self.db.update_recommendation_status(recommendation_id, new_status, operator_notes)
            except Exception as ex:
                print(f"[!] Warning updating DB recommendation status: {ex}")

        return {
            "success": True,
            "recommendation_id": recommendation_id,
            "new_status": new_status,
            "operator_notes": operator_notes,
            "updated_at": rec["updated_at"]
        }

    def explain_recommendation_by_id(self, recommendation_id: str) -> Dict[str, Any]:
        """Retrieve full explainability breakdown for a recommendation."""
        if recommendation_id not in self._active_recommendations:
            return {"success": False, "error": f"Recommendation '{recommendation_id}' not found"}

        rec = self._active_recommendations[recommendation_id]
        prob_id = rec.get("problem_id")
        problem = self._active_problems.get(prob_id, {})
        explanation = self.explainability_service.explain_recommendation(problem, rec)
        return {
            "success": True,
            "recommendation": rec,
            "explanation": explanation
        }

    def _persist_problem_and_recommendation(self, problem: Dict[str, Any], rec: Dict[str, Any]):
        """Persist problem and recommendation records to SQLite."""
        if hasattr(self.db, "record_traffic_problem"):
            self.db.record_traffic_problem(problem)
        if hasattr(self.db, "record_traffic_recommendation"):
            self.db.record_traffic_recommendation(rec)

# Singleton Instance
_detector_instance: Optional[TrafficProblemDetector] = None

def get_traffic_problem_detector(db=None) -> TrafficProblemDetector:
    global _detector_instance
    if _detector_instance is None:
        if db is None:
            try:
                from stage7_city_intelligence.traffic_database import TrafficDatabase
                db = TrafficDatabase()
            except Exception:
                db = None
        _detector_instance = TrafficProblemDetector(db=db)
    return _detector_instance
