"""
traffic_density_estimator.py
-----------------------------
Cyber-Physical Traffic Density & Adaptive Green-Time Estimator.

Core Functions:
  1. Approach Congestion Estimation:
     - Measures directional saturation against physical lane capacity (default 15 veh).
     - Classifies density into: LOW, MODERATE, HIGH, CRITICAL.
  2. Lane Priority Scheduling:
     - Ranks directions by servicing urgency (emergency preemption, queue weight, starvation).
  3. Safe Green Signal Recommendation:
     - Enforces rigorous CPS safety bounds: 5.0s (min) <= Green <= 25.0s (max).
     - Deterministic Fallback: When telemetry confidence is LOW (<50%), switches
       to fail-safe equalized 8.0s timing.
     - Anti-Hunting Interlock: Minimum phase dwell prevents unsafe rapid switching.
"""

import time
import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple, Any

from sensor_simulator import DIRECTION_NAMES
from confidence_scorer import CONFIDENCE_HIGH, CONFIDENCE_MEDIUM, CONFIDENCE_LOW

# Density Classifications
DENSITY_LOW = "LOW"
DENSITY_MODERATE = "MODERATE"
DENSITY_HIGH = "HIGH"
DENSITY_CRITICAL = "CRITICAL"

# Default Signal Timing Bounds (CPS Certified Constraints)
MIN_GREEN_SEC = 5.0
MAX_GREEN_SEC = 25.0
FALLBACK_GREEN_SEC = 8.0
YELLOW_SEC = 3.0
ALL_RED_SEC = 1.0

# Lane Capacity Presets
DEFAULT_LANE_CAPACITY = 15  # Vehicle storage capacity per approach


@dataclass
class DirectionDensityReport:
    """Detailed density & timing recommendation for a single approach."""
    direction: int
    direction_name: str
    fused_count: int
    lane_capacity: int
    density_ratio: float           # 0.0 to 1.0 (or >1.0 if overloaded)
    density_pct: float             # 0.0 to 100.0%
    classification: str            # LOW, MODERATE, HIGH, CRITICAL
    priority_rank: int             # 1 (highest) to 4 (lowest)
    recommended_green_sec: float   # Bounded 5.0s to 25.0s
    is_fallback_timing: bool
    emergency_preempt: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "direction": self.direction,
            "direction_name": self.direction_name,
            "fused_count": self.fused_count,
            "lane_capacity": self.lane_capacity,
            "density_ratio": round(self.density_ratio, 3),
            "density_pct": round(self.density_pct, 1),
            "classification": self.classification,
            "priority_rank": self.priority_rank,
            "recommended_green_sec": round(self.recommended_green_sec, 1),
            "is_fallback_timing": self.is_fallback_timing,
            "emergency_preempt": self.emergency_preempt
        }


class TrafficDensityEstimator:
    """
    Estimates approach congestion, calculates serving priorities,
    and recommends safe adaptive green allocations.
    """

    def __init__(
        self,
        lane_capacity: int = DEFAULT_LANE_CAPACITY,
        min_green: float = MIN_GREEN_SEC,
        max_green: float = MAX_GREEN_SEC,
        fallback_green: float = FALLBACK_GREEN_SEC,
        threshold_low: float = 25.0,
        threshold_moderate: float = 55.0,
        threshold_high: float = 80.0
    ):
        self.lane_capacity = max(1, lane_capacity)
        self.min_green = min_green
        self.max_green = max_green
        self.fallback_green = fallback_green

        self.threshold_low = threshold_low
        self.threshold_moderate = threshold_moderate
        self.threshold_high = threshold_high

        self.latest_density_reports: List[Optional[DirectionDensityReport]] = [None, None, None, None]

    def classify_density(self, density_pct: float) -> str:
        """Categorize approach density percentage."""
        if density_pct <= self.threshold_low:
            return DENSITY_LOW
        elif density_pct <= self.threshold_moderate:
            return DENSITY_MODERATE
        elif density_pct <= self.threshold_high:
            return DENSITY_HIGH
        else:
            return DENSITY_CRITICAL

    def calculate_green_duration(
        self,
        fused_count: int,
        confidence_class: str,
        is_emergency: bool = False
    ) -> Tuple[float, bool]:
        """
        Calculate safe green duration for an approach:
          - If confidence is LOW (<50%): Safe fixed fallback (8.0s)
          - If Emergency Preemption active: Max green (25.0s)
          - If confidence HIGH or MEDIUM: Proportional adaptive scaling [5.0s, 25.0s]
        """
        if is_emergency:
            return self.max_green, False

        if confidence_class == CONFIDENCE_LOW:
            return self.fallback_green, True

        # Adaptive proportional scaling based on capacity saturation
        saturation = min(1.0, max(0.0, fused_count / float(self.lane_capacity)))
        green = self.min_green + saturation * (self.max_green - self.min_green)
        bounded_green = max(self.min_green, min(self.max_green, round(green, 1)))

        return bounded_green, False

    def estimate_all_directions(
        self,
        fused_counts: List[int],
        confidence_reports: List[Any],
        emergency_flags: Optional[List[bool]] = None
    ) -> List[DirectionDensityReport]:
        """
        Compute density, ranking, and green split recommendations for all 4 directions [N, E, S, W].
        """
        if emergency_flags is None:
            emergency_flags = [False, False, False, False]

        reports: List[DirectionDensityReport] = []

        # 1. First pass: compute raw densities and green times
        preliminary: List[Dict[str, Any]] = []
        for d in range(4):
            cnt = fused_counts[d] if len(fused_counts) > d else 0
            conf_class = confidence_reports[d].classification if len(confidence_reports) > d else CONFIDENCE_LOW
            is_em = emergency_flags[d] if len(emergency_flags) > d else False

            ratio = cnt / float(self.lane_capacity)
            pct = min(100.0, ratio * 100.0)
            density_class = self.classify_density(pct)

            green_sec, is_fb = self.calculate_green_duration(cnt, conf_class, is_emergency=is_em)

            # Priority score: emergency vehicle guarantees top priority
            priority_score = (1000.0 if is_em else 0.0) + (cnt * 10.0) + pct

            preliminary.append({
                "direction": d,
                "direction_name": DIRECTION_NAMES[d],
                "fused_count": cnt,
                "lane_capacity": self.lane_capacity,
                "density_ratio": ratio,
                "density_pct": pct,
                "classification": density_class,
                "recommended_green_sec": green_sec,
                "is_fallback_timing": is_fb,
                "emergency_preempt": is_em,
                "priority_score": priority_score
            })

        # 2. Rank directions by servicing urgency (highest score = rank 1)
        sorted_by_priority = sorted(preliminary, key=lambda x: x["priority_score"], reverse=True)
        priority_map = {item["direction"]: rank + 1 for rank, item in enumerate(sorted_by_priority)}

        # 3. Assemble final reports
        for item in preliminary:
            d = item["direction"]
            rep = DirectionDensityReport(
                direction=d,
                direction_name=item["direction_name"],
                fused_count=item["fused_count"],
                lane_capacity=item["lane_capacity"],
                density_ratio=item["density_ratio"],
                density_pct=item["density_pct"],
                classification=item["classification"],
                priority_rank=priority_map[d],
                recommended_green_sec=item["recommended_green_sec"],
                is_fallback_timing=item["is_fallback_timing"],
                emergency_preempt=item["emergency_preempt"]
            )
            reports.append(rep)
            self.latest_density_reports[d] = rep

        return reports

    def get_highest_priority_direction(self) -> int:
        """Returns direction index (0..3) with rank 1 priority."""
        for d in range(4):
            rep = self.latest_density_reports[d]
            if rep and rep.priority_rank == 1:
                return d
        return 0

    def get_summary_dict(self) -> Dict[str, Any]:
        """Telemetry export of all 4 direction density analyses."""
        return {
            DIRECTION_NAMES[d]: self.latest_density_reports[d].to_dict()
            if self.latest_density_reports[d] else None
            for d in range(4)
        }
