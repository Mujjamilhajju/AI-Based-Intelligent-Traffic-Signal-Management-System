"""
confidence_scorer.py
---------------------
Cyber-Physical System (CPS) Confidence Scoring Engine.

Computes a calibrated 0–100% confidence score across 5 key dimensions:
  1. Multi-Sensor Availability & Redundancy (Camera, ILD, IR, US presence)
  2. Camera Detection Reliability & FPS stability
  3. Physical Sensor Health & Heartbeat Verification
  4. Inter-Source Agreement & Variance (consensus among independent modalities)
  5. Telemetry Freshness & Latency Degradation

Confidence Classifications:
  - HIGH   : 80.0% – 100.0% (Adaptive optimization fully enabled)
  - MEDIUM : 50.0% – 79.9%  (Cautious adaptive splits with conservative bounds)
  - LOW    : Below 50.0%    (Safe fallback to deterministic round-robin)
"""

import time
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any

from sensor_simulator import (
    ALL_SENSOR_TYPES,
    DIRECTION_NAMES,
    STALE_THRESHOLD_SEC
)
from sensor_manager import SensorManager
from sensor_fusion import FusedDirectionResult, SOURCE_CAMERA

CONFIDENCE_HIGH = "HIGH"
CONFIDENCE_MEDIUM = "MEDIUM"
CONFIDENCE_LOW = "LOW"

# Default Component Weights in Composite Scoring
DEFAULT_WEIGHT_AVAILABILITY = 0.25
DEFAULT_WEIGHT_CAMERA = 0.25
DEFAULT_WEIGHT_HEALTH = 0.20
DEFAULT_WEIGHT_AGREEMENT = 0.15
DEFAULT_WEIGHT_FRESHNESS = 0.15


@dataclass
class ConfidenceReport:
    """Detailed confidence breakdown for a single direction or intersection-wide."""
    score_pct: float               # 0.0 to 100.0
    classification: str            # HIGH, MEDIUM, LOW
    availability_subscore: float   # 0.0 to 1.0
    camera_subscore: float         # 0.0 to 1.0
    health_subscore: float         # 0.0 to 1.0
    agreement_subscore: float      # 0.0 to 1.0
    freshness_subscore: float      # 0.0 to 1.0
    active_sources_count: int
    reasons: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "score_pct": round(self.score_pct, 1),
            "classification": self.classification,
            "availability_subscore": round(self.availability_subscore, 3),
            "camera_subscore": round(self.camera_subscore, 3),
            "health_subscore": round(self.health_subscore, 3),
            "agreement_subscore": round(self.agreement_subscore, 3),
            "freshness_subscore": round(self.freshness_subscore, 3),
            "active_sources_count": self.active_sources_count,
            "reasons": list(self.reasons)
        }


class ConfidenceScorer:
    """
    Calibrated Cyber-Physical Confidence Scorer.
    Calculates lane-wise and intersection-wide trust scores with configurable thresholds.
    """

    def __init__(
        self,
        high_threshold: float = 80.0,
        medium_threshold: float = 50.0,
        weight_avail: float = DEFAULT_WEIGHT_AVAILABILITY,
        weight_cam: float = DEFAULT_WEIGHT_CAMERA,
        weight_health: float = DEFAULT_WEIGHT_HEALTH,
        weight_agree: float = DEFAULT_WEIGHT_AGREEMENT,
        weight_fresh: float = DEFAULT_WEIGHT_FRESHNESS
    ):
        self.high_threshold = high_threshold
        self.medium_threshold = medium_threshold

        # Normalize weights to sum to 1.0
        total_w = weight_avail + weight_cam + weight_health + weight_agree + weight_fresh
        self.w_avail = weight_avail / total_w
        self.w_cam = weight_cam / total_w
        self.w_health = weight_health / total_w
        self.w_agree = weight_agree / total_w
        self.w_fresh = weight_fresh / total_w

        # Cache for latest direction-level reports
        self.latest_direction_reports: List[Optional[ConfidenceReport]] = [None, None, None, None]
        self.latest_global_report: Optional[ConfidenceReport] = None

    def set_thresholds(self, high: float, medium: float):
        """Configure classification cutoffs."""
        if 0.0 <= medium < high <= 100.0:
            self.high_threshold = float(high)
            self.medium_threshold = float(medium)

    def classify_score(self, score_pct: float) -> str:
        """Classify a numeric score into HIGH, MEDIUM, or LOW."""
        if score_pct >= self.high_threshold:
            return CONFIDENCE_HIGH
        elif score_pct >= self.medium_threshold:
            return CONFIDENCE_MEDIUM
        else:
            return CONFIDENCE_LOW

    # -------------------------------------------------------------------------
    # Direction-Level Scoring
    # -------------------------------------------------------------------------

    def score_direction(
        self,
        direction: int,
        sensor_manager: SensorManager,
        fused_result: Optional[FusedDirectionResult] = None,
        camera_available: bool = True,
        camera_reliability: float = 0.92,
        current_time: Optional[float] = None
    ) -> ConfidenceReport:
        """
        Compute multi-factor confidence score for a single approach.
        """
        now = time.time() if current_time is None else current_time
        reasons: List[str] = []

        # 1. Availability Subscore (Camera + 3 physical sensors)
        max_possible_sources = 4
        active_sources = 0

        if camera_available:
            active_sources += 1

        avail_ratio = sensor_manager.get_direction_availability(direction, current_time=now)
        physical_active_count = int(round(avail_ratio * len(ALL_SENSOR_TYPES)))
        active_sources += physical_active_count

        if active_sources >= 4:
            s_avail = 1.0
        elif active_sources == 3:
            s_avail = 0.85
        elif active_sources == 2:
            s_avail = 0.55
            reasons.append("Moderate redundancy: Only 2 sensor modalities active")
        elif active_sources == 1:
            s_avail = 0.25
            reasons.append("Critically low redundancy: Only 1 sensor modality active")
        else:
            s_avail = 0.0
            reasons.append("Sensor starvation: Zero active sensors on approach")

        # 2. Camera Subscore
        if camera_available:
            s_cam = max(0.0, min(1.0, camera_reliability))
        else:
            s_cam = 0.0  # Camera offline provides zero optical confidence
            reasons.append("Camera offline: Relying solely on physical sensors")

        # 3. Sensor Health Subscore
        health_matrix = sensor_manager.get_sensor_health_matrix(current_time=now)
        dir_keys = [k for k in health_matrix.keys() if f"_{DIRECTION_NAMES[direction].lower()}" in k]
        if dir_keys:
            healthy_count = sum(1 for k in dir_keys if health_matrix[k].get("health_status") == "HEALTHY")
            s_health = healthy_count / float(len(dir_keys))
            if s_health < 1.0:
                reasons.append(f"{len(dir_keys) - healthy_count} physical sensors degraded or offline")
        else:
            s_health = 0.0

        # 4. Agreement / Consensus Subscore
        if fused_result is not None and len(fused_result.contributing_sources) > 1:
            # Variance among sources
            var = fused_result.agreement_variance
            # Variance <= 1.0 gives near 1.0; variance >= 16.0 drops toward 0.3
            s_agree = max(0.2, 1.0 / (1.0 + (var * 0.15)))
            if fused_result.outlier_sources:
                s_agree *= 0.80
                reasons.append(f"Conflicting readings rejected from: {', '.join(fused_result.outlier_sources)}")
        else:
            s_agree = 0.20 if active_sources == 1 else 0.0

        # 5. Freshness Subscore
        valid_readings = sensor_manager.get_valid_readings_for_direction(direction, current_time=now)
        if valid_readings:
            ages = [max(0.0, now - r.timestamp) for r in valid_readings]
            avg_age = sum(ages) / float(len(ages))
            s_fresh = max(0.0, 1.0 - (avg_age / STALE_THRESHOLD_SEC))
            if s_fresh < 0.6:
                reasons.append(f"Telemetry latency elevated (avg age {avg_age:.2f}s)")
        else:
            s_fresh = 0.0

        # Composite Score Calculation (0.0 to 100.0)
        raw_composite = (
            (self.w_avail * s_avail) +
            (self.w_cam * s_cam) +
            (self.w_health * s_health) +
            (self.w_agree * s_agree) +
            (self.w_fresh * s_fresh)
        )

        score_pct = max(0.0, min(100.0, raw_composite * 100.0))
        classification = self.classify_score(score_pct)

        if not reasons:
            reasons.append("All sensor channels healthy, fresh, and unanimous")

        report = ConfidenceReport(
            score_pct=score_pct,
            classification=classification,
            availability_subscore=s_avail,
            camera_subscore=s_cam,
            health_subscore=s_health,
            agreement_subscore=s_agree,
            freshness_subscore=s_fresh,
            active_sources_count=active_sources,
            reasons=reasons
        )

        self.latest_direction_reports[direction] = report
        return report

    # -------------------------------------------------------------------------
    # Global Intersection Scoring
    # -------------------------------------------------------------------------

    def score_all_directions(
        self,
        sensor_manager: SensorManager,
        fused_results: Optional[List[FusedDirectionResult]] = None,
        camera_available: bool = True,
        camera_reliability: float = 0.92,
        current_time: Optional[float] = None
    ) -> Tuple[List[ConfidenceReport], ConfidenceReport]:
        """
        Evaluate confidence across all 4 approaches and compute aggregate intersection confidence.
        Returns: (list_of_4_reports, global_intersection_report)
        """
        now = time.time() if current_time is None else current_time
        dir_reports: List[ConfidenceReport] = []

        for d in range(4):
            f_res = fused_results[d] if fused_results and len(fused_results) > d else None
            rep = self.score_direction(
                direction=d,
                sensor_manager=sensor_manager,
                fused_result=f_res,
                camera_available=camera_available,
                camera_reliability=camera_reliability,
                current_time=now
            )
            dir_reports.append(rep)

        # Global aggregate: weighted harmonic or average with penalty for weakest link
        avg_score = sum(r.score_pct for r in dir_reports) / 4.0
        min_score = min(r.score_pct for r in dir_reports)

        # Global score emphasizes the worst approach (bottleneck principle)
        global_score = (0.70 * avg_score) + (0.30 * min_score)
        global_class = self.classify_score(global_score)

        global_reasons: List[str] = []
        if min_score < self.medium_threshold:
            global_reasons.append(f"Critical approach failure detected (minimum confidence: {min_score:.1f}%)")
        elif not camera_available:
            global_reasons.append("Global camera offline — operating in physical sensor fallback")
        else:
            global_reasons.append("Intersection telemetry operating within safe operational bounds")

        global_report = ConfidenceReport(
            score_pct=global_score,
            classification=global_class,
            availability_subscore=sum(r.availability_subscore for r in dir_reports) / 4.0,
            camera_subscore=sum(r.camera_subscore for r in dir_reports) / 4.0,
            health_subscore=sum(r.health_subscore for r in dir_reports) / 4.0,
            agreement_subscore=sum(r.agreement_subscore for r in dir_reports) / 4.0,
            freshness_subscore=sum(r.freshness_subscore for r in dir_reports) / 4.0,
            active_sources_count=sum(r.active_sources_count for r in dir_reports),
            reasons=global_reasons
        )

        self.latest_global_report = global_report
        return dir_reports, global_report
