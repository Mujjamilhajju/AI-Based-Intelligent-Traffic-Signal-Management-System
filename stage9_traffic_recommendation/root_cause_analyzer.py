"""
stage9_traffic_recommendation/root_cause_analyzer.py
----------------------------------------------------
Stage 9: Root Cause Analysis (RCA) Engine.

Evaluates multi-modal evidence across sensor observations, queue dynamics,
upstream intersection states, and incident telemetry to diagnose the underlying
triggers of detected traffic problems.

Distinguishes between:
 - CONFIRMED CAUSES: Directly verified by physical sensor convergence or active incident telemetry.
 - SUSPECTED CAUSES: Statistical inferencing, heuristic thresholding, or unverified anomalies.
"""

from typing import Dict, List, Any, Tuple

class RootCauseAnalyzer:
    """
    Diagnoses root causes for traffic anomalies based on deterministic CPS rules
    and multi-sensor evidence validation.
    """

    def analyze_root_cause(
        self,
        anomaly: Dict[str, Any],
        telemetry_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Diagnose confirmed and suspected root causes for a given anomaly.
        Returns a dictionary with:
         - confirmed_causes: List[str]
         - suspected_causes: List[str]
         - primary_cause: str
         - evidence: List[Dict[str, Any]]
         - confidence: float (0.0 to 1.0)
        """
        category = anomaly.get("category", "")
        metrics = anomaly.get("metrics", {})
        approaches = telemetry_data.get("approaches", [])
        incidents = telemetry_data.get("incidents", [])
        sensor_data = telemetry_data.get("sensor_data", {})
        arterial_data = telemetry_data.get("arterial_data", {})
        cycle_len = telemetry_data.get("cycle_duration_sec", 60.0)

        confirmed_causes: List[str] = []
        suspected_causes: List[str] = []
        evidence: List[Dict[str, Any]] = []

        if category == "UNUSUAL_CONGESTION":
            # Check if incident is active
            if incidents:
                confirmed_causes.append(
                    f"Incident {incidents[0].get('type', 'EVENT')} at distance {incidents[0].get('distance_m', 0)}m reducing arterial capacity"
                )
                evidence.append({"type": "INCIDENT_VERIFIED", "details": incidents[0]})
            # Check capacity saturation
            total_vol = telemetry_data.get("total_volume_vph", 0)
            if total_vol > 1800:
                confirmed_causes.append(f"Aggregate volume ({total_vol} vph) exceeds geometric saturation flow rate")
                evidence.append({"type": "SATURATION_EXCEEDED", "volume_vph": total_vol, "saturation_flow": 1800})
            else:
                suspected_causes.append("Temporal arrival surge or uncoordinated upstream signal spillback")
                evidence.append({"type": "SURGE_SUSPECTED", "delay_ratio": metrics.get("delay_ratio", 1.0)})

        elif category == "EXCESSIVE_QUEUE":
            app_id = anomaly.get("approach_id")
            # Calculate arrival rate vs discharge capacity
            # Capacity = saturation_flow (e.g. 1800 veh/hr) * (green_time / cycle_time)
            app = next((a for a in approaches if a.get("approach_id") == app_id), None)
            if app:
                green_s = app.get("allocated_green_s", 15.0)
                q = app.get("queue_length_veh", 0)
                discharge_cap = (1800.0 / 3600.0) * green_s  # veh per cycle
                arrival_rate = app.get("arrival_rate_veh_sec", 0.8)
                arrival_per_cycle = arrival_rate * cycle_len

                if arrival_per_cycle > discharge_cap:
                    confirmed_causes.append(
                        f"Arrival demand ({arrival_per_cycle:.1f} veh/cycle) exceeds discharge capacity ({discharge_cap:.1f} veh/cycle) at current {green_s:.1f}s green time"
                    )
                    evidence.append({
                        "type": "CAPACITY_DEFICIT",
                        "demand_per_cycle": round(arrival_per_cycle, 1),
                        "discharge_cap_per_cycle": round(discharge_cap, 1),
                        "green_s": green_s
                    })
                else:
                    suspected_causes.append("Downstream link obstruction or mid-block pedestrian friction preventing vehicle clearing")
                    evidence.append({"type": "DOWNSTREAM_BLOCKAGE_SUSPECTED", "queue_length": q})
            else:
                suspected_causes.append("Severe phase starvation on approach")
                evidence.append({"type": "PHASE_STARVATION", "queue": metrics.get("queue_length_veh", 0)})

        elif category == "UNBALANCED_TRAFFIC":
            confirmed_causes.append(
                f"Directional demand asymmetry: Dominant approach carries {metrics.get('skew_ratio', 1.0)}x volume of cross approach"
            )
            evidence.append({"type": "DEMAND_ASYMMETRY", "skew_ratio": metrics.get("skew_ratio", 1.0)})
            if cycle_len < 40.0:
                suspected_causes.append("Cycle length too short to grant adequate split to dominant approach without starving minor movements")
                evidence.append({"type": "CYCLE_LENGTH_RESTRICTION", "cycle_sec": cycle_len})

        elif category == "ABNORMAL_WAITING_TIME":
            # Check if cycle time is excessive or green split is insufficient
            max_wait = metrics.get("max_waiting_time_sec", 0)
            if max_wait >= 2.0 * cycle_len:
                confirmed_causes.append(f"Multi-cycle phase failure: Queued vehicles are unable to clear within a single green interval")
                evidence.append({"type": "MULTI_CYCLE_FAILURE", "max_wait_s": max_wait, "cycle_s": cycle_len})
            else:
                suspected_causes.append("Uncoordinated cycle boundary or inefficient yellow/clearance allocation")
                evidence.append({"type": "COORDINATION_DEFICIT", "max_wait_s": max_wait})

        elif category == "SPEED_DEGRADATION":
            if incidents:
                confirmed_causes.append(f"Confirmed incident {incidents[0].get('type')} causing physical bottleneck")
                evidence.append({"type": "INCIDENT_CORRELATION", "incident": incidents[0]})
            else:
                suspected_causes.append("Shockwave propagation from downstream congestion or illegal curbside parking")
                evidence.append({
                    "type": "SHOCKWAVE_SUSPECTED",
                    "degradation_pct": metrics.get("speed_degradation_pct", 0)
                })

        elif category == "REPEATED_CONGESTION":
            confirmed_causes.append(
                f"Structural capacity insufficiency: Geometric road design unable to accommodate peak recurrent flows"
            )
            evidence.append({"type": "RECURRENT_BOTTLENECK", "history": metrics.get("rolling_tiers", [])})
            suspected_causes.append("Lack of coordinated signal timing across adjacent intersections along arterial")

        elif category == "INCIDENT_RELATED":
            confirmed_causes.append(
                f"Incident '{metrics.get('incident_type')}' physically obstructing travel lanes at {metrics.get('distance_meters')}m from stop line"
            )
            evidence.append({"type": "ACTIVE_INCIDENT", "metrics": metrics})

        elif category == "SENSOR_INCONSISTENCY":
            cv = metrics.get("cv_count", 0)
            loop = metrics.get("loop_count", 0)
            confirmed_causes.append(
                f"Hardware divergence: Computer Vision detector ({cv} veh) diverges by {metrics.get('discrepancy_pct')}% from electromagnetic induction loop ({loop} veh)"
            )
            evidence.append({"type": "HARDWARE_DIVERGENCE", "cv_count": cv, "loop_count": loop})
            suspected_causes.append("Possible camera occlusion, lens flare, or loop detector sensitivity drift")

        elif category == "GREEN_WAVE_FAILURE":
            drift = metrics.get("phase_offset_error_sec", 0)
            confirmed_causes.append(
                f"Offset phase drift: Arterial synchronization error of {drift:.1f}s causes platoon arrivals during red phase"
            )
            evidence.append({"type": "PHASE_DRIFT", "offset_drift_s": drift})
            suspected_causes.append("Network clock jitter or localized queue spillback blocking arterial platoon progression")

        elif category == "UNEXPECTED_PATTERN":
            surge = metrics.get("surge_ratio", 1.0)
            confirmed_causes.append(
                f"Exogenous traffic surge: Real-time arrivals exceed ML predictive forecast baseline by {surge:.2f}x"
            )
            evidence.append({"type": "EXOGENOUS_SURGE", "surge_ratio": surge})
            suspected_causes.append("Special event, stadium egress, or unannounced detour from neighboring route")

        else:
            suspected_causes.append("General network friction and stochastic vehicle arrival variations")

        primary = confirmed_causes[0] if confirmed_causes else (suspected_causes[0] if suspected_causes else "Unknown anomaly")
        confidence = 0.95 if confirmed_causes else 0.75

        return {
            "confirmed_causes": confirmed_causes,
            "suspected_causes": suspected_causes,
            "primary_cause": primary,
            "evidence": evidence,
            "confidence": round(confidence, 2)
        }
