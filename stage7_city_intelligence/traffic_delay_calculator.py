"""
stage7_city_intelligence/traffic_delay_calculator.py
-----------------------------------------------------
Deterministic Cyber-Physical Traffic Delay Calculator.

Formula:
  Delay Seconds = max(0.0, Traffic Duration - Static Duration)
  Traffic Delay Percentage = ((Traffic Duration - Static Duration) / Static Duration) * 100.0
"""

from typing import Tuple, Dict, Any


def calculate_traffic_delay_percentage(traffic_duration_s: float, static_duration_s: float) -> float:
    """
    Standard formula function:
    Traffic Delay Percentage = ((Traffic Duration - Static Duration) / Static Duration) * 100
    """
    s_dur = float(static_duration_s)
    t_dur = float(traffic_duration_s)

    if s_dur <= 0.0:
        return 0.0

    if t_dur <= s_dur:
        return 0.0

    delay_pct = ((t_dur - s_dur) / s_dur) * 100.0
    return round(delay_pct, 2)


class TrafficDelayCalculator:
    """
    Computes absolute delay seconds and normalized delay percentages.
    """

    @staticmethod
    def calculate_delay(
        traffic_duration_sec: float,
        static_duration_sec: float
    ) -> Dict[str, float]:
        """
        Calculate traffic delay metrics between traffic-aware and free-flow static durations.
        """
        static_sec = max(0.0, float(static_duration_sec))
        traffic_sec = max(0.0, float(traffic_duration_sec))

        if static_sec <= 0.0:
            return {
                "static_duration_sec": 0.0,
                "traffic_duration_sec": traffic_sec,
                "delay_seconds": 0.0,
                "delay_percentage": 0.0
            }

        delay_seconds = max(0.0, traffic_sec - static_sec)
        delay_percentage = round((delay_seconds / static_sec) * 100.0, 2)

        return {
            "static_duration_sec": round(static_sec, 1),
            "traffic_duration_sec": round(traffic_sec, 1),
            "delay_seconds": round(delay_seconds, 1),
            "delay_percentage": delay_percentage
        }
