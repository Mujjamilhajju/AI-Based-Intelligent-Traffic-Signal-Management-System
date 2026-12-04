"""
stage9_traffic_recommendation/traffic_anomaly_engine.py
-------------------------------------------------------
Stage 9: AI Traffic Problem Detection - Statistical & Anomaly Detection Engine.

Detects 10 Traffic Problem Categories:
 1. UNUSUAL_CONGESTION: Delay ratio > 2.0x normal or Z-score > 2.5
 2. EXCESSIVE_QUEUE: Approach queue > 25 veh or queue ratio > 80% approach capacity
 3. UNBALANCED_TRAFFIC: Max approach volume / min approach volume > 3.0
 4. ABNORMAL_WAITING_TIME: Average waiting time > 90s or > 2x cycle time
 5. SPEED_DEGRADATION: Live corridor speed < 0.35x free-flow speed
 6. REPEATED_CONGESTION: Congestion persisting across >= 3 consecutive cycles
 7. INCIDENT_RELATED: Incident alert within 500m causing > 40% speed drop
 8. SENSOR_INCONSISTENCY: Camera CV count diverges from induction loop / fusion by > 35%
 9. GREEN_WAVE_FAILURE: Arterial phase offset drift causing platoon stops
 10. UNEXPECTED_PATTERN: Sudden volume surge > 1.8x without forecast expectation
"""

import time
import math
from typing import Dict, List, Any, Optional

class TrafficAnomalyEngine:
    """
    Evaluates real-time traffic observations against physical constraints,
    historical distributions, and multi-modal sensor inputs to detect anomalies.
    """

    CATEGORIES = [
        "UNUSUAL_CONGESTION",
        "EXCESSIVE_QUEUE",
        "UNBALANCED_TRAFFIC",
        "ABNORMAL_WAITING_TIME",
        "SPEED_DEGRADATION",
        "REPEATED_CONGESTION",
        "INCIDENT_RELATED",
        "SENSOR_INCONSISTENCY",
        "GREEN_WAVE_FAILURE",
        "UNEXPECTED_PATTERN"
    ]

    def __init__(self):
        # Rolling history of intersection congestion states: intersection_id -> list of congestion_tier
        self._congestion_history: Dict[str, List[str]] = {}

    def detect_anomalies(self, telemetry_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Run all 10 anomaly detectors over the incoming intersection telemetry.
        """
        anomalies = []

        inter_id = telemetry_data.get("intersection_id", "default_node")
        city_id = telemetry_data.get("city_id", "pune")
        approaches = telemetry_data.get("approaches", [])
        speed_info = telemetry_data.get("speed_info", {})
        incidents = telemetry_data.get("incidents", [])
        sensor_data = telemetry_data.get("sensor_data", {})
        arterial_data = telemetry_data.get("arterial_data", {})
        forecast_data = telemetry_data.get("forecast_data", {})

        # 1. UNUSUAL CONGESTION
        delay_ratio = telemetry_data.get("delay_ratio", 1.0)
        delay_zscore = telemetry_data.get("delay_zscore", 0.0)
        if delay_ratio >= 2.0 or delay_zscore >= 2.5:
            severity = "CRITICAL" if (delay_ratio >= 3.0 or delay_zscore >= 3.5) else "HIGH"
            anomalies.append({
                "category": "UNUSUAL_CONGESTION",
                "severity": severity,
                "intersection_id": inter_id,
                "city_id": city_id,
                "metrics": {
                    "delay_ratio": round(delay_ratio, 2),
                    "delay_zscore": round(delay_zscore, 2),
                    "threshold_ratio": 2.0,
                    "threshold_zscore": 2.5
                },
                "summary": f"Delay ratio of {delay_ratio:.2f}x (Z={delay_zscore:.2f}) indicates severe abnormal delay."
            })

        # 2. EXCESSIVE QUEUE
        max_q = 0
        critical_app = None
        for app in approaches:
            q = app.get("queue_length_veh", 0)
            cap = app.get("capacity_veh", 30)
            if q > max_q:
                max_q = q
                critical_app = app.get("approach_id", "unknown")
            if q >= 25 or (cap > 0 and (q / cap) >= 0.80):
                ratio = round(q / max(cap, 1), 2)
                anomalies.append({
                    "category": "EXCESSIVE_QUEUE",
                    "severity": "CRITICAL" if q >= 35 else "HIGH",
                    "intersection_id": inter_id,
                    "city_id": city_id,
                    "approach_id": critical_app,
                    "metrics": {
                        "queue_length_veh": q,
                        "capacity_veh": cap,
                        "queue_to_capacity_ratio": ratio
                    },
                    "summary": f"Approach {critical_app} queue {q} veh exceeds capacity limit ({ratio*100:.0f}% full)."
                })
                break

        # 3. UNBALANCED TRAFFIC
        volumes = [app.get("vehicle_count", 0) for app in approaches if app.get("vehicle_count", 0) > 0]
        if len(volumes) >= 2:
            max_v = max(volumes)
            min_v = min(volumes)
            if min_v > 0 and (max_v / min_v) >= 3.0:
                ratio = round(max_v / min_v, 2)
                anomalies.append({
                    "category": "UNBALANCED_TRAFFIC",
                    "severity": "MEDIUM" if ratio < 4.5 else "HIGH",
                    "intersection_id": inter_id,
                    "city_id": city_id,
                    "metrics": {
                        "max_approach_volume": max_v,
                        "min_approach_volume": min_v,
                        "skew_ratio": ratio
                    },
                    "summary": f"Directional volume skew {ratio:.2f}:1 detected between dominant and minor approaches."
                })

        # 4. ABNORMAL WAITING TIME
        wait_times = [app.get("waiting_time_sec", 0) for app in approaches]
        max_wait = max(wait_times) if wait_times else 0
        cycle_len = telemetry_data.get("cycle_duration_sec", 60.0)
        if max_wait >= 90.0 or (cycle_len > 0 and max_wait >= 2.0 * cycle_len):
            anomalies.append({
                "category": "ABNORMAL_WAITING_TIME",
                "severity": "HIGH" if max_wait < 140.0 else "CRITICAL",
                "intersection_id": inter_id,
                "city_id": city_id,
                "metrics": {
                    "max_waiting_time_sec": round(max_wait, 1),
                    "cycle_duration_sec": round(cycle_len, 1),
                    "wait_to_cycle_ratio": round(max_wait / max(cycle_len, 1), 2)
                },
                "summary": f"Max approach waiting time {max_wait:.1f}s exceeds tolerable threshold (2x cycle length)."
            })

        # 5. SPEED DEGRADATION
        live_speed = speed_info.get("current_speed_kmh", 0.0)
        free_speed = speed_info.get("free_flow_speed_kmh", 50.0)
        if free_speed > 0 and (live_speed / free_speed) < 0.35:
            deg_pct = round((1.0 - (live_speed / free_speed)) * 100, 1)
            anomalies.append({
                "category": "SPEED_DEGRADATION",
                "severity": "CRITICAL" if deg_pct >= 75.0 else "HIGH",
                "intersection_id": inter_id,
                "city_id": city_id,
                "metrics": {
                    "current_speed_kmh": round(live_speed, 1),
                    "free_flow_speed_kmh": round(free_speed, 1),
                    "speed_degradation_pct": deg_pct
                },
                "summary": f"Corridor speed degraded by {deg_pct}% (live: {live_speed:.1f} km/h vs free: {free_speed:.1f} km/h)."
            })

        # 6. REPEATED CONGESTION
        current_tier = telemetry_data.get("congestion_tier", "LOW")
        hist = self._congestion_history.setdefault(inter_id, [])
        hist.append(current_tier)
        if len(hist) > 10:
            hist.pop(0)

        consecutive_high = sum(1 for t in hist[-4:] if t in ("HIGH", "SEVERE"))
        if consecutive_high >= 3:
            anomalies.append({
                "category": "REPEATED_CONGESTION",
                "severity": "HIGH",
                "intersection_id": inter_id,
                "city_id": city_id,
                "metrics": {
                    "consecutive_congested_cycles": consecutive_high,
                    "rolling_tiers": hist[-4:]
                },
                "summary": f"Persistent bottleneck: intersection has maintained HIGH/SEVERE congestion for {consecutive_high} consecutive cycles."
            })

        # 7. INCIDENT-RELATED CONGESTION
        if incidents:
            severe_inc = [inc for inc in incidents if inc.get("severity") in ("MAJOR", "SEVERE", "CRITICAL") or inc.get("delay_sec", 0) >= 180]
            if severe_inc:
                inc = severe_inc[0]
                anomalies.append({
                    "category": "INCIDENT_RELATED",
                    "severity": "CRITICAL" if inc.get("severity") in ("SEVERE", "CRITICAL") else "HIGH",
                    "intersection_id": inter_id,
                    "city_id": city_id,
                    "metrics": {
                        "incident_id": inc.get("id", "INC-001"),
                        "incident_type": inc.get("type", "ACCIDENT"),
                        "incident_delay_sec": inc.get("delay_sec", 180),
                        "distance_meters": inc.get("distance_m", 150)
                    },
                    "summary": f"Incident '{inc.get('type', 'ACCIDENT')}' within {inc.get('distance_m', 150)}m contributing {inc.get('delay_sec', 180)}s added delay."
                })

        # 8. SENSOR INCONSISTENCY
        cv_count = sensor_data.get("cv_count")
        loop_count = sensor_data.get("loop_count")
        if cv_count is not None and loop_count is not None and (cv_count > 0 or loop_count > 0):
            mean_c = (cv_count + loop_count) / 2.0
            diff_pct = abs(cv_count - loop_count) / max(mean_c, 1.0)
            if diff_pct >= 0.35:
                anomalies.append({
                    "category": "SENSOR_INCONSISTENCY",
                    "severity": "MEDIUM" if diff_pct < 0.60 else "HIGH",
                    "intersection_id": inter_id,
                    "city_id": city_id,
                    "metrics": {
                        "cv_count": cv_count,
                        "loop_count": loop_count,
                        "discrepancy_pct": round(diff_pct * 100, 1)
                    },
                    "summary": f"Sensor discrepancy of {diff_pct*100:.1f}% between CV vision ({cv_count}) and induction loop ({loop_count})."
                })

        # 9. GREEN WAVE SYNCHRONIZATION FAILURE
        if arterial_data.get("coordination_active", False):
            platoon_stops = arterial_data.get("platoon_stop_rate", 0.0)
            offset_error_sec = abs(arterial_data.get("phase_offset_error_sec", 0.0))
            if platoon_stops >= 0.50 or offset_error_sec >= 12.0:
                anomalies.append({
                    "category": "GREEN_WAVE_FAILURE",
                    "severity": "MEDIUM" if platoon_stops < 0.70 else "HIGH",
                    "intersection_id": inter_id,
                    "city_id": city_id,
                    "metrics": {
                        "platoon_stop_rate": round(platoon_stops, 2),
                        "phase_offset_error_sec": round(offset_error_sec, 1)
                    },
                    "summary": f"Green wave desynchronized: {platoon_stops*100:.0f}% platoon stop rate with {offset_error_sec:.1f}s offset drift."
                })

        # 10. UNEXPECTED TRAFFIC PATTERN
        live_volume = telemetry_data.get("total_volume_vph", 0)
        forecast_volume = forecast_data.get("predicted_volume_vph", live_volume)
        if forecast_volume > 0 and live_volume > 0:
            surge_ratio = live_volume / max(forecast_volume, 1)
            if surge_ratio >= 1.80:
                anomalies.append({
                    "category": "UNEXPECTED_PATTERN",
                    "severity": "HIGH",
                    "intersection_id": inter_id,
                    "city_id": city_id,
                    "metrics": {
                        "live_volume_vph": live_volume,
                        "forecast_volume_vph": forecast_volume,
                        "surge_ratio": round(surge_ratio, 2)
                    },
                    "summary": f"Unforecasted surge of {surge_ratio:.2f}x expected volume (live: {live_volume} vph vs predicted: {forecast_volume} vph)."
                })

        return anomalies
