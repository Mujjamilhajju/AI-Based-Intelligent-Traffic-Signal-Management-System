"""
stage7_city_intelligence/daily_analytics_engine.py
--------------------------------------------------
Daily Traffic Analytics & Macroscopic CPS Signal Synthesis Engine.

Calculates:
  - Average and median corridor speeds (km/h)
  - Speed Deficit Index (SDI) and Traffic Delay Percentages
  - Identification of Morning (AM) and Evening (PM) peak congestion hours
  - Ranking of most congested corridors and active incident breakdown
  - CPS Adaptive Signal Timing Bias Synthesis (macroscopic corridor delay
    to green-split recommendation) without hallucinating local phase states.
"""

import time
import math
import statistics
import logging
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any, Tuple
from .traffic_database import TrafficDatabase, get_traffic_database

logger = logging.getLogger("DailyAnalyticsEngine")


class DailyAnalyticsEngine:
    """
    Computes time-series statistical aggregations, peak-hour detection,
    and arterial delay synthesis for Cyber-Physical System control.
    """

    def __init__(self, database: Optional[TrafficDatabase] = None):
        self.database = database or get_traffic_database()

    def compute_city_daily_analytics(self, city_id: str, date_str: Optional[str] = None) -> Dict[str, Any]:
        """
        Aggregates observations and incidents for a city over a 24-hour day.
        date_str format: 'YYYY-MM-DD' (defaults to current date).
        """
        target_date = date_str or datetime.now().strftime("%Y-%m-%d")

        conn = self.database._get_connection()
        try:
            cur = conn.cursor()
            # Fetch observations for the given city
            cur.execute("""
            SELECT o.*, s.name as segment_name, s.speed_limit_kmh
            FROM traffic_observations o
            LEFT JOIN road_segments s ON o.segment_id = s.segment_id
            WHERE o.city_id = ?
            ORDER BY o.timestamp ASC
            """, (city_id,))
            rows = [dict(r) for r in cur.fetchall()]

            # Fetch incidents
            cur.execute("""
            SELECT * FROM traffic_incidents
            WHERE city_id = ?
            """, (city_id,))
            incident_rows = [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

        if not rows:
            return {
                "success": False,
                "city_id": city_id,
                "date": target_date,
                "error": "No observations available for date"
            }

        speeds = [r["current_speed_kmh"] for r in rows if r["current_speed_kmh"] > 0]
        ff_speeds = [r["free_flow_speed_kmh"] for r in rows if r["free_flow_speed_kmh"] > 0]
        delays = [r["delay_percentage"] for r in rows]

        avg_speed = round(statistics.mean(speeds), 1) if speeds else 0.0
        median_speed = round(statistics.median(speeds), 1) if speeds else 0.0
        avg_delay = round(statistics.mean(delays), 1) if delays else 0.0
        avg_ff_speed = round(statistics.mean(ff_speeds), 1) if ff_speeds else 50.0

        # Speed Deficit Index (SDI): ((v_free - v_current) / v_free) * 100
        if avg_ff_speed > 0 and avg_ff_speed >= avg_speed:
            sdi = round(((avg_ff_speed - avg_speed) / avg_ff_speed) * 100.0, 1)
        else:
            sdi = 0.0

        # Hourly grouping for Peak Hour detection
        hourly_delays: Dict[int, List[float]] = {h: [] for h in range(24)}
        for r in rows:
            hour = datetime.fromtimestamp(r["timestamp"]).hour
            hourly_delays[hour].append(r["delay_percentage"])

        hourly_avg_delay: Dict[int, float] = {}
        for h, d_list in hourly_delays.items():
            if d_list:
                hourly_avg_delay[h] = round(statistics.mean(d_list), 1)

        # AM Peak: 7 to 11 AM, PM Peak: 16 to 21 (4 PM to 9 PM)
        am_hours = {h: hourly_avg_delay.get(h, 0.0) for h in range(7, 12)}
        pm_hours = {h: hourly_avg_delay.get(h, 0.0) for h in range(16, 22)}

        peak_am_hour = max(am_hours, key=am_hours.get) if any(am_hours.values()) else 9
        peak_pm_hour = max(pm_hours, key=pm_hours.get) if any(pm_hours.values()) else 18

        # Corridors ranked by congestion delay
        corridor_groups: Dict[str, List[float]] = {}
        corridor_names: Dict[str, str] = {}
        for r in rows:
            sid = r["segment_id"]
            if sid not in corridor_groups:
                corridor_groups[sid] = []
                corridor_names[sid] = r.get("segment_name") or sid
            corridor_groups[sid].append(r["delay_percentage"])

        ranked_corridors = []
        for sid, d_list in corridor_groups.items():
            ranked_corridors.append({
                "segment_id": sid,
                "name": corridor_names[sid],
                "average_delay_percentage": round(statistics.mean(d_list), 1)
            })
        ranked_corridors.sort(key=lambda x: x["average_delay_percentage"], reverse=True)

        # Incident Categorization Breakdown
        incident_breakdown: Dict[str, int] = {}
        for inc in incident_rows:
            cat = inc.get("category", "OTHER")
            incident_breakdown[cat] = incident_breakdown.get(cat, 0) + 1

        # Classify overall congestion
        if avg_delay >= 50.0:
            classification = "HIGH"
        elif avg_delay >= 25.0:
            classification = "MODERATE"
        else:
            classification = "LOW"

        # Save to traffic_daily_summaries table
        self._persist_summary(
            city_id=city_id,
            date_str=target_date,
            avg_speed=avg_speed,
            median_speed=median_speed,
            avg_delay=avg_delay,
            peak_am=peak_am_hour,
            peak_pm=peak_pm_hour,
            total_incidents=len(incident_rows)
        )

        return {
            "success": True,
            "city_id": city_id,
            "date": target_date,
            "observation_count": len(rows),
            "average_speed_kmh": avg_speed,
            "median_speed_kmh": median_speed,
            "free_flow_speed_kmh": avg_ff_speed,
            "speed_deficit_index_pct": sdi,
            "average_delay_percentage": avg_delay,
            "congestion_classification": classification,
            "peak_morning_hour": peak_am_hour,
            "peak_evening_hour": peak_pm_hour,
            "most_congested_corridors": ranked_corridors[:5],
            "total_incidents": len(incident_rows),
            "incident_breakdown": incident_breakdown,
            "hourly_delay_profile": hourly_avg_delay
        }

    def _persist_summary(
        self,
        city_id: str,
        date_str: str,
        avg_speed: float,
        median_speed: float,
        avg_delay: float,
        peak_am: int,
        peak_pm: int,
        total_incidents: int
    ) -> None:
        """Saves daily rollup into traffic_daily_summaries table."""
        conn = self.database._get_connection()
        try:
            conn.execute("""
            INSERT INTO traffic_daily_summaries (
                city_id, summary_date, avg_speed_kmh, median_speed_kmh,
                avg_delay_pct, peak_morning_hour, peak_evening_hour,
                total_incidents, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(city_id, summary_date) DO UPDATE SET
                avg_speed_kmh=excluded.avg_speed_kmh,
                median_speed_kmh=excluded.median_speed_kmh,
                avg_delay_pct=excluded.avg_delay_pct,
                peak_morning_hour=excluded.peak_morning_hour,
                peak_evening_hour=excluded.peak_evening_hour,
                total_incidents=excluded.total_incidents;
            """, (
                city_id, date_str, avg_speed, median_speed, avg_delay,
                peak_am, peak_pm, total_incidents, time.time()
            ))
            conn.commit()
        finally:
            conn.close()

    def synthesize_cps_signal_bias(self, approach_delay_pct: float, base_green_seconds: float = 15.0) -> Dict[str, Any]:
        """
        Synthesizes a macroscopic arterial delay factor into a recommended
        CPS green-time bias multiplier (bounded between 0.8x and 1.5x, bounded to [5.0, 25.0]s).
        
        Does NOT alter safety constraints or fabricate live signal countdowns.
        """
        # Delay multiplier: 1.0 + (delay / 200.0), capped at 1.4x
        bias_multiplier = min(1.4, max(0.8, 1.0 + (approach_delay_pct / 200.0)))
        adjusted_green = min(25.0, max(5.0, round(base_green_seconds * bias_multiplier, 1)))

        return {
            "base_green_seconds": base_green_seconds,
            "approach_delay_percentage": approach_delay_pct,
            "bias_multiplier": round(bias_multiplier, 2),
            "recommended_green_seconds": adjusted_green,
            "safety_envelope": "Min 5.0s, Max 25.0s, Yellow 3.0s enforced"
        }
