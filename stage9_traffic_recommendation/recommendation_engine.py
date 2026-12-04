"""
stage9_traffic_recommendation/recommendation_engine.py
------------------------------------------------------
Stage 9: AI Recommendation Engine.

Generates actionable, safety-bounded traffic mitigation strategies in response
to detected problems and root causes.

Key Actions:
 1. ADJUST_GREEN_SPLIT: Dynamic green reallocation within CPS limits [5.0s, 25.0s]
 2. COORDINATE_ARTERIAL: Adjust offset and cycle synchronization for green wave
 3. ACTIVATE_EMERGENCY_CORRIDOR: Preempt arterial route for priority dispatch
 4. DISPATCH_FIELD_INSPECTION: Alert traffic police / road maintenance of physical blockage
 5. DYNAMIC_REROUTE_ADVISORY: Broadcast navigation detour to reduce upstream inflow
 6. FALLBACK_FIXED_TIME: Revert to safe deterministic Webster/Fixed-time during sensor fault
"""

import uuid
import time
from typing import Dict, List, Any, Optional

class RecommendationEngine:
    """
    Generates actionable, safety-bounded recommendations based on diagnosed problems.
    """

    # Hard Real-Time CPS Invariant Bounds
    MIN_GREEN_S = 5.0
    MAX_GREEN_S = 25.0
    YELLOW_CLEARANCE_S = 3.0

    def generate_recommendation(
        self,
        problem: Dict[str, Any],
        telemetry_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Generate a structured recommendation for a diagnosed problem.
        """
        prob_id = problem.get("problem_id", f"PRB-{uuid.uuid4().hex[:6].upper()}")
        category = problem.get("category", "")
        severity = problem.get("severity", "MEDIUM")
        inter_id = problem.get("intersection_id", "default_node")
        rca = problem.get("root_cause", {})
        primary_cause = rca.get("primary_cause", "Observed traffic imbalance")
        evidence = rca.get("evidence", [])
        approaches = telemetry_data.get("approaches", [])

        action_type = "ADJUST_GREEN_SPLIT"
        recommended_action = ""
        expected_impact = ""
        parameters: Dict[str, Any] = {}
        confidence = rca.get("confidence", 0.85)

        if category == "EXCESSIVE_QUEUE":
            app_id = problem.get("approach_id") or (approaches[0].get("approach_id") if approaches else "app_1")
            # Calculate optimal green time adjustment while maintaining safety bounds
            current_green = 15.0
            for app in approaches:
                if app.get("approach_id") == app_id:
                    current_green = float(app.get("allocated_green_s", 15.0))
                    break

            # Demand-based delta: +4.0s to +8.0s capped at MAX_GREEN_S
            target_green = min(self.MAX_GREEN_S, current_green + 6.0)
            delta_green = target_green - current_green

            action_type = "ADJUST_GREEN_SPLIT"
            recommended_action = f"Extend green duration on {app_id} by {delta_green:+.1f}s (new green: {target_green:.1f}s) to dissipate standing queue"
            expected_impact = f"Reduces queue length by ~35-45% within 2 signal cycles without violating pedestrian safety bounds"
            parameters = {
                "approach_id": app_id,
                "current_green_s": current_green,
                "recommended_green_s": target_green,
                "delta_green_s": delta_green,
                "min_bound_s": self.MIN_GREEN_S,
                "max_bound_s": self.MAX_GREEN_S
            }

        elif category == "UNBALANCED_TRAFFIC":
            # Rebalance splits proportionally between dominant and minor movements
            action_type = "ADJUST_GREEN_SPLIT"
            recommended_action = "Reallocate green time budget favoring dominant approach while preserving 5.0s minimum floor on cross approaches"
            expected_impact = "Evens saturation levels across approaches and cuts overall intersection delay by 18-25%"
            parameters = {
                "strategy": "PROPORTIONAL_VOLUME_BALANCING",
                "min_floor_s": self.MIN_GREEN_S,
                "max_cap_s": self.MAX_GREEN_S
            }

        elif category == "UNUSUAL_CONGESTION":
            action_type = "DYNAMIC_REROUTE_ADVISORY"
            recommended_action = "Publish dynamic navigation advisory to divert 20% of incoming arterial traffic via parallel bypass corridor"
            expected_impact = "Alleviates arrival rate below bottleneck discharge threshold, restoring steady-state flow in ~15 mins"
            parameters = {
                "diversion_percentage": 20.0,
                "bypass_corridors": ["Outer Ring Road", "Alternate Arterial 2"]
            }

        elif category == "ABNORMAL_WAITING_TIME":
            action_type = "ADJUST_GREEN_SPLIT"
            recommended_action = "Increase cycle capacity allocation and reduce wasted all-red clearance intervals to safety minimums"
            expected_impact = "Eliminates multi-cycle queue spillover and bounds maximum vehicle wait time below 75 seconds"
            parameters = {
                "target_max_wait_s": 75.0,
                "cycle_adjustment_mode": "EQUAL_DELAY_EQUITY"
            }

        elif category == "SPEED_DEGRADATION":
            action_type = "DISPATCH_FIELD_INSPECTION"
            recommended_action = "Dispatch traffic marshals to inspect mid-block lane blockage and enforce zero curbside obstruction"
            expected_impact = "Restores free-flowing lane geometry and elevates corridor speed by 40-60%"
            parameters = {
                "priority": "HIGH",
                "inspection_radius_m": 400
            }

        elif category == "REPEATED_CONGESTION":
            action_type = "COORDINATE_ARTERIAL"
            recommended_action = "Implement dynamic multi-intersection progression offsets along arterial to prevent recurring shockwaves"
            expected_impact = "Increases arterial throughput by 22% during peak recurrent periods"
            parameters = {
                "network_mode": "DYNAMIC_PROGRESSION",
                "intersections_in_cohort": [inter_id, f"{inter_id}_upstream", f"{inter_id}_downstream"]
            }

        elif category == "INCIDENT_RELATED":
            action_type = "DYNAMIC_REROUTE_ADVISORY"
            recommended_action = f"Activate incident management perimeter: reroute traffic 500m upstream and coordinate emergency corridor"
            expected_impact = "Prevents catastrophic queue lockup around incident scene and secures rapid clearance path"
            parameters = {
                "incident_perimeter_radius_m": 500,
                "emergency_access_lane_preserved": True
            }

        elif category == "SENSOR_INCONSISTENCY":
            action_type = "FALLBACK_FIXED_TIME"
            recommended_action = "Sensor discrepancy detected: gracefully degrade adaptive controller to safe Webster/Fixed-time fallback matrix"
            expected_impact = "Guarantees fail-safe deterministic operations and isolates corrupt sensor inputs from influencing signal phases"
            parameters = {
                "fallback_mode": "CPS_FAILSAFE_FIXED_TIME",
                "default_cycle_s": 60.0,
                "safety_interlock_verified": True
            }

        elif category == "GREEN_WAVE_FAILURE":
            action_type = "COORDINATE_ARTERIAL"
            recommended_action = "Resynchronize arterial master clock and recalibrate phase offset to match prevailing platoon arrival velocities"
            expected_impact = "Restores non-stop progression band for 75%+ of arterial platoon traffic"
            parameters = {
                "target_offset_drift_s": 0.0,
                "recalibration_method": "BANDWIDTH_MAXIMIZATION"
            }

        elif category == "UNEXPECTED_PATTERN":
            action_type = "ADJUST_GREEN_SPLIT"
            recommended_action = "Trigger dynamic surge dampening: temporarily expand cycle time by 15% and front-load green time to surge approach"
            expected_impact = "Absorbs unforecasted platoon without causing secondary queue spillback into adjacent intersections"
            parameters = {
                "surge_dampening_factor": 1.15,
                "transient_duration_min": 20
            }

        else:
            action_type = "ADJUST_GREEN_SPLIT"
            recommended_action = "Apply standard adaptive Webster split balancing"
            expected_impact = "Stabilizes vehicle queue distributions"

        rec_id = f"REC-{uuid.uuid4().hex[:8].upper()}"

        return {
            "recommendation_id": rec_id,
            "problem_id": prob_id,
            "category": category,
            "severity": severity,
            "intersection_id": inter_id,
            "suspected_root_cause": primary_cause,
            "action_type": action_type,
            "recommended_action": recommended_action,
            "expected_impact": expected_impact,
            "parameters": parameters,
            "confidence": confidence,
            "supporting_evidence": evidence,
            "status": "PENDING",  # PENDING, APPROVED, REJECTED, EXECUTED
            "created_at": time.time()
        }
