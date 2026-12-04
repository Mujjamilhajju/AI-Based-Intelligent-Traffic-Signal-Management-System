"""
stage7_city_intelligence/congestion_analyzer.py
------------------------------------------------
Congestion Tier Analyzer for Real-World City Corridors.

Classifications (Project-Defined):
  - LOW      : Delay <= 15.0% (Free-flowing / minor fluctuation)
  - MODERATE : 15.0% < Delay <= 40.0% (Normal peak congestion)
  - HIGH     : 40.0% < Delay <= 75.0% (Heavy queueing / bottleneck)
  - CRITICAL : Delay > 75.0% (Severe gridlock / incident)

CPS Constraint Notice:
  Google Maps Platform provides corridor travel delays and speed categories,
  NOT individual lane-wise vehicle counts or queue lengths.
  This module explicitly labels classifications as project-defined.
"""

from typing import Dict, Any, Optional

CONGESTION_LOW = "LOW"
CONGESTION_MODERATE = "MODERATE"
CONGESTION_HIGH = "HIGH"
CONGESTION_CRITICAL = "CRITICAL"

TIER_LOW = CONGESTION_LOW
TIER_MODERATE = CONGESTION_MODERATE
TIER_HIGH = CONGESTION_HIGH
TIER_CRITICAL = CONGESTION_CRITICAL

DEFAULT_THRESHOLD_LOW = 15.0
DEFAULT_THRESHOLD_MODERATE = 40.0
DEFAULT_THRESHOLD_HIGH = 75.0


def classify_congestion(delay_percentage: float) -> str:
    """Helper function to classify delay percentage into a project tier."""
    pct = max(0.0, float(delay_percentage))
    if pct <= DEFAULT_THRESHOLD_LOW:
        return TIER_LOW
    elif pct <= DEFAULT_THRESHOLD_MODERATE:
        return TIER_MODERATE
    elif pct <= DEFAULT_THRESHOLD_HIGH:
        return TIER_HIGH
    else:
        return TIER_CRITICAL


class CongestionAnalyzer:
    """
    Classifies road corridor congestion levels based on traffic delay percentage.
    """

    def __init__(
        self,
        threshold_low: float = DEFAULT_THRESHOLD_LOW,
        threshold_moderate: float = DEFAULT_THRESHOLD_MODERATE,
        threshold_high: float = DEFAULT_THRESHOLD_HIGH
    ):
        self.threshold_low = threshold_low
        self.threshold_moderate = threshold_moderate
        self.threshold_high = threshold_high

    def classify_delay(self, delay_percentage: float) -> str:
        """Classify a numeric delay percentage into a congestion category."""
        pct = max(0.0, float(delay_percentage))
        if pct <= self.threshold_low:
            return CONGESTION_LOW
        elif pct <= self.threshold_moderate:
            return CONGESTION_MODERATE
        elif pct <= self.threshold_high:
            return CONGESTION_HIGH
        else:
            return CONGESTION_CRITICAL

    def analyze(self, traffic_duration_s: float, static_duration_s: float) -> Dict[str, Any]:
        """Convenience method calculating delay percentage and tier."""
        from .traffic_delay_calculator import calculate_traffic_delay_percentage
        delay_pct = calculate_traffic_delay_percentage(traffic_duration_s, static_duration_s)
        tier = self.classify_delay(delay_pct)
        return {
            "delay_percentage": delay_pct,
            "tier": tier,
            "disclaimer": "Project-defined classification derived from Google Routes delay analytics."
        }

    def analyze_approach(
        self,
        delay_info: Dict[str, float],
        speed_intervals: Optional[list] = None
    ) -> Dict[str, Any]:
        """
        Assemble structured congestion intelligence packet.
        """
        delay_pct = delay_info.get("delay_percentage", 0.0)
        category = self.classify_delay(delay_pct)

        # Count occurrences of speed types
        jam_detected = False
        slow_detected = False
        if speed_intervals:
            for s in speed_intervals:
                spd = s.get("speed", "NORMAL")
                if spd == "TRAFFIC_JAM":
                    jam_detected = True
                elif spd == "SLOW":
                    slow_detected = True

        return {
            "congestion_category": category,
            "delay_percentage": delay_pct,
            "delay_seconds": delay_info.get("delay_seconds", 0.0),
            "traffic_jam_detected": jam_detected,
            "slowdown_detected": slow_detected,
            "provenance_disclaimer": "Project-defined classification derived from Google Routes delay",
            "lane_vehicle_count": "NOT_MEASURED_BY_GOOGLE"
        }
