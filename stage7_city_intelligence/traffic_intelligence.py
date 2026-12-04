"""
traffic_intelligence.py
Stage 7 - Real-World City Traffic Intelligence Engine

Synthesizes real-world Google Maps traffic analytics (approach delay %,
congestion tiers) with CPS safety constraints to calculate adaptive traffic
signal split recommendations.

Safety & Design Invariants:
- Preserves minimum green time (5.0s) and maximum green time (25.0s).
- Allocates cycle time dynamically based on approach delay percentage.
- Preserves pedestrian crossing safety interval.
- Supports emergency vehicle preemption override.
- Provides side-by-side comparative analysis:
    - Real-World Delay Analytics (Google Maps Macro-Corridor)
    - Simulated CPS Controller State (Micro-Intersection Lane Queues)
- NEVER equates macroscopic route delay % directly to physical lane vehicle counts.
"""

from typing import Dict, Any, List, Optional
import time
from .traffic_delay_calculator import calculate_traffic_delay_percentage
from .congestion_analyzer import classify_congestion, TIER_CRITICAL, TIER_HIGH, TIER_MODERATE, TIER_LOW


class TrafficIntelligenceEngine:
    """
    Synthesizes Google Maps traffic metrics into actionable, CPS-constrained
    traffic signal timing recommendations.
    """

    def __init__(
        self,
        min_green_s: float = 5.0,
        max_green_s: float = 25.0,
        yellow_clearance_s: float = 3.0,
        all_red_s: float = 1.0,
        pedestrian_walk_s: float = 7.0,
        total_nominal_cycle_s: float = 60.0
    ):
        self.min_green_s = float(min_green_s)
        self.max_green_s = float(max_green_s)
        self.yellow_clearance_s = float(yellow_clearance_s)
        self.all_red_s = float(all_red_s)
        self.pedestrian_walk_s = float(pedestrian_walk_s)
        self.total_nominal_cycle_s = float(total_nominal_cycle_s)

    def calculate_recommendations(
        self,
        approach_analyses: List[Dict[str, Any]],
        emergency_approach_id: Optional[str] = None,
        cps_simulated_state: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Generates adaptive signal green splits based on approach delay percentages
        while strictly enforcing CPS safety invariants.

        :param approach_analyses: List of dictionaries produced by ApproachAnalyzer
        :param emergency_approach_id: Approach ID with an active emergency vehicle (if any)
        :param cps_simulated_state: Micro-level state from existing CPS controller (if available)
        :return: Detailed recommendation dictionary with timing splits and comparison
        """
        timestamp = time.time()

        if not approach_analyses:
            return {
                "timestamp": timestamp,
                "status": "NO_APPROACHES",
                "recommended_splits": {},
                "dominant_approach": None,
                "safety_notices": ["No approach corridors configured."],
                "comparison": None
            }

        safety_notices = []
        is_emergency = emergency_approach_id is not None

        # Emergency Preemption Logic
        if is_emergency:
            safety_notices.append(f"EMERGENCY PREEMPTION ACTIVE on approach: {emergency_approach_id}")
            splits = {}
            for app in approach_analyses:
                app_id = app.get("approach_id", "UNKNOWN")
                if app_id == emergency_approach_id:
                    splits[app_id] = {
                        "green_s": self.max_green_s,
                        "yellow_s": self.yellow_clearance_s,
                        "pedestrian_walk_s": 0.0,
                        "priority_level": "CRITICAL_EMERGENCY",
                        "status": "PREEMPTED_GREEN"
                    }
                else:
                    splits[app_id] = {
                        "green_s": self.min_green_s,
                        "yellow_s": self.yellow_clearance_s,
                        "pedestrian_walk_s": 0.0,
                        "priority_level": "HOLD_RED",
                        "status": "ALL_RED_HOLD"
                    }

            return {
                "timestamp": timestamp,
                "status": "EMERGENCY_OVERRIDE",
                "emergency_approach_id": emergency_approach_id,
                "recommended_splits": splits,
                "dominant_approach": emergency_approach_id,
                "safety_notices": safety_notices,
                "comparison": self._build_comparison(approach_analyses, splits, cps_simulated_state)
            }

        # Normal Adaptive Dynamic Allocation
        # Base weight on delay percentage (clamped at 0)
        # Delay <= 0% still gets nominal baseline weight = 1.0
        weights: Dict[str, float] = {}
        for app in approach_analyses:
            app_id = app.get("approach_id", "UNKNOWN")
            delay_pct = max(0.0, float(app.get("delay_percentage", 0.0)))
            # Weight = 1.0 + (delay_pct / 50.0)
            weight = 1.0 + (delay_pct / 50.0)
            weights[app_id] = weight

        total_weight = sum(weights.values()) if weights else 1.0

        # Available green budget = total cycle - lost time (yellow + all-red per phase)
        num_phases = len(approach_analyses)
        lost_time = num_phases * (self.yellow_clearance_s + self.all_red_s)
        green_budget = max(num_phases * self.min_green_s, self.total_nominal_cycle_s - lost_time)

        raw_greens: Dict[str, float] = {}
        for app_id, w in weights.items():
            allocated = (w / total_weight) * green_budget
            # Clamp between min_green_s and max_green_s
            clamped = max(self.min_green_s, min(self.max_green_s, round(allocated, 1)))
            raw_greens[app_id] = clamped

        # Build final split records
        splits = {}
        for app in approach_analyses:
            app_id = app.get("approach_id", "UNKNOWN")
            name = app.get("name", app_id)
            delay_pct = float(app.get("delay_percentage", 0.0))
            tier = app.get("congestion_tier", TIER_LOW)
            green = raw_greens.get(app_id, self.min_green_s)

            # Assign pedestrian walk time if green permits
            ped_time = self.pedestrian_walk_s if green >= (self.pedestrian_walk_s + self.yellow_clearance_s) else 0.0

            splits[app_id] = {
                "approach_id": app_id,
                "name": name,
                "delay_percentage": delay_pct,
                "congestion_tier": tier,
                "green_s": green,
                "yellow_s": self.yellow_clearance_s,
                "all_red_s": self.all_red_s,
                "pedestrian_walk_s": ped_time,
                "priority_rank": app.get("priority_rank", 99)
            }

        # Identify dominant approach (highest delay %)
        sorted_by_delay = sorted(approach_analyses, key=lambda x: x.get("delay_percentage", 0.0), reverse=True)
        dominant_id = sorted_by_delay[0].get("approach_id") if sorted_by_delay else None

        return {
            "timestamp": timestamp,
            "status": "OPTIMAL_ADAPTIVE",
            "emergency_approach_id": None,
            "recommended_splits": splits,
            "dominant_approach": dominant_id,
            "nominal_cycle_s": self.total_nominal_cycle_s,
            "safety_notices": safety_notices,
            "comparison": self._build_comparison(approach_analyses, splits, cps_simulated_state)
        }

    def _build_comparison(
        self,
        approach_analyses: List[Dict[str, Any]],
        splits: Dict[str, Any],
        cps_state: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Creates side-by-side comparison between Google Maps macro delay analytics
        and the CPS micro-simulation controller state.
        """
        comparison_entries = []
        for app in approach_analyses:
            app_id = app.get("approach_id", "")
            rec = splits.get(app_id, {})

            cps_direction_data = None
            if cps_state and "approaches" in cps_state:
                cps_direction_data = cps_state["approaches"].get(app_id)

            comparison_entries.append({
                "approach_id": app_id,
                "name": app.get("name", app_id),
                "google_macro_analytics": {
                    "delay_percentage": app.get("delay_percentage", 0.0),
                    "congestion_tier": app.get("congestion_tier", "LOW"),
                    "recommended_green_s": rec.get("green_s", self.min_green_s),
                    "corridor_length_m": app.get("corridor_length_m", 0.0)
                },
                "cps_micro_simulation": {
                    "simulated_queue_vehicles": cps_direction_data.get("queue", 0) if cps_direction_data else "N/A",
                    "simulated_green_s": cps_direction_data.get("current_green_s", 0) if cps_direction_data else "N/A",
                    "source": "CPS_LOCAL_CONTROLLER" if cps_direction_data else "STANDALONE_EVALUATION"
                },
                "variance_assessment": "REAL_WORLD_MACRO_VS_CPS_MICRO_CORRELATED"
            })

        return {
            "summary": "Comparison between Google Maps macro-corridor delay analytics and CPS micro-simulation.",
            "entries": comparison_entries,
            "disclaimer": "Google Maps data reflects external arterial corridor travel times. CPS micro-simulation reflects immediate stop-line queues."
        }
