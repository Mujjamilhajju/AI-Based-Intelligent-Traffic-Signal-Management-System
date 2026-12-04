"""
sensor_fusion.py
-----------------
Cyber-Physical Multi-Source Sensor Fusion Engine.

Combines heterogeneous traffic sensing streams:
  1. Real-world / Synthetic Computer Vision Camera (CameraValidator / cv_counts)
  2. Inductive Loop Detectors (ILD)
  3. Infrared Vehicle Detection Sensors (IR)
  4. Ultrasonic Pulse-Echo Profilers (US)

Key CPS Engineering Safeguards:
  - Calibrated Convex Fusion: Fuses redundant observations of the SAME queue using
    dynamic reliability weighting (NEVER naive summation, avoiding double-counting).
  - Outlier & Conflicting Reading Detection: Statistical median deviation filtering.
  - Data Freshness Verification: Discards expired or stale channel telemetry (>3.0s).
  - Graceful Fallback: Seamless degradation when primary camera or physical sensors drop offline.
"""

import time
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any

from sensor_simulator import (
    SensorReading,
    ALL_SENSOR_TYPES,
    DIRECTION_NAMES,
    SENSOR_INDUCTIVE_LOOP,
    SENSOR_INFRARED,
    SENSOR_ULTRASONIC,
    STALE_THRESHOLD_SEC
)
from sensor_manager import SensorManager

SOURCE_CAMERA = "camera"
ALL_SOURCES = [SOURCE_CAMERA, SENSOR_INDUCTIVE_LOOP, SENSOR_INFRARED, SENSOR_ULTRASONIC]

# Empirical Base Weights (derived from physical precision & environmental resistance)
DEFAULT_FUSION_WEIGHTS: Dict[str, float] = {
    SENSOR_INDUCTIVE_LOOP: 0.95,  # High precision, weather-immune
    SOURCE_CAMERA: 0.92,         # Rich spatial perception, lighting-sensitive
    SENSOR_INFRARED: 0.88,       # Sharp optical break, occlusion-prone in heavy queues
    SENSOR_ULTRASONIC: 0.82      # Distance profiling, acoustic scatter
}


@dataclass
class FusedDirectionResult:
    """Detailed fusion diagnostics and estimated vehicle count for one approach."""
    direction: int
    direction_name: str
    fused_count: int
    continuous_estimate: float
    contributing_sources: List[str]
    outlier_sources: List[str]
    raw_counts: Dict[str, int]
    effective_weights: Dict[str, float]
    agreement_variance: float
    is_fallback: bool
    timestamp: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "direction": self.direction,
            "direction_name": self.direction_name,
            "fused_count": self.fused_count,
            "continuous_estimate": round(self.continuous_estimate, 2),
            "contributing_sources": list(self.contributing_sources),
            "outlier_sources": list(self.outlier_sources),
            "raw_counts": {k: int(v) for k, v in self.raw_counts.items()},
            "effective_weights": {k: round(v, 3) for k, v in self.effective_weights.items()},
            "agreement_variance": round(self.agreement_variance, 3),
            "is_fallback": self.is_fallback,
            "timestamp": round(self.timestamp, 3)
        }


class SensorFusionEngine:
    """
    Multi-Modal Sensor Fusion Engine for Lane-Wise Queue Estimation.
    """

    def __init__(
        self,
        base_weights: Optional[Dict[str, float]] = None,
        outlier_deviation_ratio: float = 0.40,
        outlier_min_diff: int = 3,
        stale_threshold_sec: float = STALE_THRESHOLD_SEC
    ):
        self.weights = dict(DEFAULT_FUSION_WEIGHTS)
        if base_weights:
            self.weights.update(base_weights)

        self.outlier_deviation_ratio = outlier_deviation_ratio
        self.outlier_min_diff = outlier_min_diff
        self.stale_threshold_sec = stale_threshold_sec

        # Cached latest fusion output per direction: 0..3
        self.latest_fused_results: List[Optional[FusedDirectionResult]] = [None, None, None, None]

        # Historical count buffer for exponential smoothing
        self._smoothed_counts: List[float] = [0.0, 0.0, 0.0, 0.0]
        self._smoothing_alpha: float = 0.85  # 0.85 new observation + 0.15 past

    def set_source_weight(self, source_name: str, weight: float):
        """Dynamically reconfigure trust weight for a sensing modality."""
        if source_name in ALL_SOURCES:
            self.weights[source_name] = max(0.01, min(1.0, float(weight)))

    def get_source_weight(self, source_name: str) -> float:
        return self.weights.get(source_name, 0.5)

    # -------------------------------------------------------------------------
    # Core Outlier & Conflict Rejection
    # -------------------------------------------------------------------------

    def _detect_outliers(
        self,
        source_counts: Dict[str, int]
    ) -> Tuple[List[str], List[str]]:
        """
        Identify conflicting readings using median deviation:
          - If >= 3 active sources, compute median.
          - Any reading differing by > max(outlier_min_diff, median * outlier_deviation_ratio) is an outlier.
        Returns: (inliers, outliers)
        """
        if len(source_counts) < 3:
            return list(source_counts.keys()), []

        counts = sorted(source_counts.values())
        n = len(counts)
        if n % 2 == 1:
            median_val = float(counts[n // 2])
        else:
            median_val = (counts[n // 2 - 1] + counts[n // 2]) / 2.0

        threshold = max(float(self.outlier_min_diff), median_val * self.outlier_deviation_ratio)

        inliers: List[str] = []
        outliers: List[str] = []

        for src, cnt in source_counts.items():
            if abs(cnt - median_val) > threshold:
                outliers.append(src)
            else:
                inliers.append(src)

        # Safety: If all sources got rejected, retain all to avoid complete data starvation
        if not inliers:
            return list(source_counts.keys()), []

        return inliers, outliers

    # -------------------------------------------------------------------------
    # Directional Fusion Logic
    # -------------------------------------------------------------------------

    def fuse_direction(
        self,
        direction: int,
        sensor_manager: SensorManager,
        camera_count: Optional[int] = None,
        camera_reliability: float = 0.92,
        camera_fresh: bool = True,
        current_time: Optional[float] = None
    ) -> FusedDirectionResult:
        """
        Perform multi-source fusion for a single intersection approach.
        """
        now = time.time() if current_time is None else current_time
        dir_name = DIRECTION_NAMES[direction]

        raw_counts: Dict[str, int] = {}
        active_weights: Dict[str, float] = {}

        # 1. Ingest camera input if provided, fresh, and non-negative
        if camera_count is not None and camera_count >= 0 and camera_fresh:
            raw_counts[SOURCE_CAMERA] = camera_count
            active_weights[SOURCE_CAMERA] = self.weights[SOURCE_CAMERA] * camera_reliability

        # 2. Ingest validated physical sensor readings from SensorManager
        valid_readings = sensor_manager.get_valid_readings_for_direction(direction, current_time=now)
        for r in valid_readings:
            raw_counts[r.sensor_type] = r.count
            active_weights[r.sensor_type] = self.weights.get(r.sensor_type, 0.8) * r.reliability

        # 3. Check for starvation
        if not raw_counts:
            # Complete sensor failure fallback
            fused_res = FusedDirectionResult(
                direction=direction,
                direction_name=dir_name,
                fused_count=int(round(self._smoothed_counts[direction])),
                continuous_estimate=self._smoothed_counts[direction],
                contributing_sources=[],
                outlier_sources=[],
                raw_counts={},
                effective_weights={},
                agreement_variance=0.0,
                is_fallback=True,
                timestamp=now
            )
            self.latest_fused_results[direction] = fused_res
            return fused_res

        # 4. Outlier detection
        inliers, outliers = self._detect_outliers(raw_counts)

        # 5. Weighted Convex Combination (No double-counting)
        total_weight = 0.0
        weighted_sum = 0.0
        contributing: List[str] = []
        effective_weights: Dict[str, float] = {}

        for src in inliers:
            w = active_weights.get(src, 0.5)
            c = raw_counts[src]
            weighted_sum += w * c
            total_weight += w
            contributing.append(src)
            effective_weights[src] = w

        if total_weight > 0.0:
            raw_estimate = weighted_sum / total_weight
        else:
            raw_estimate = float(sum(raw_counts.values())) / float(len(raw_counts))

        # 6. Agreement variance calculation (spread among contributing sources)
        if len(contributing) > 1:
            variance = sum((raw_counts[s] - raw_estimate) ** 2 for s in contributing) / float(len(contributing))
        else:
            variance = 0.0

        # 7. Exponential temporal smoothing
        prev = self._smoothed_counts[direction]
        if prev == 0.0 and raw_estimate > 0:
            smoothed = raw_estimate
        else:
            smoothed = (self._smoothing_alpha * raw_estimate) + ((1.0 - self._smoothing_alpha) * prev)
        self._smoothed_counts[direction] = smoothed

        fused_integer = int(round(smoothed))

        fused_res = FusedDirectionResult(
            direction=direction,
            direction_name=dir_name,
            fused_count=fused_integer,
            continuous_estimate=smoothed,
            contributing_sources=contributing,
            outlier_sources=outliers,
            raw_counts=raw_counts,
            effective_weights=effective_weights,
            agreement_variance=variance,
            is_fallback=(len(contributing) <= 1),
            timestamp=now
        )

        self.latest_fused_results[direction] = fused_res
        return fused_res

    def fuse_all_directions(
        self,
        sensor_manager: SensorManager,
        camera_counts: Optional[List[int]] = None,
        camera_reliability: float = 0.92,
        camera_fresh: bool = True,
        current_time: Optional[float] = None
    ) -> List[FusedDirectionResult]:
        """
        Perform multi-source fusion for all 4 intersection approaches [N, E, S, W].
        """
        now = time.time() if current_time is None else current_time
        results: List[FusedDirectionResult] = []

        for d in range(4):
            cam_cnt = camera_counts[d] if camera_counts and len(camera_counts) > d else None
            res = self.fuse_direction(
                direction=d,
                sensor_manager=sensor_manager,
                camera_count=cam_cnt,
                camera_reliability=camera_reliability,
                camera_fresh=camera_fresh,
                current_time=now
            )
            results.append(res)

        return results

    def get_fused_counts(self) -> List[int]:
        """Returns integer fused vehicle counts for [N, E, S, W]."""
        counts = []
        for d in range(4):
            res = self.latest_fused_results[d]
            counts.append(res.fused_count if res else 0)
        return counts

    def get_diagnostics(self) -> List[Dict[str, Any]]:
        """Returns diagnostic dictionaries for all 4 directions."""
        diag = []
        for d in range(4):
            res = self.latest_fused_results[d]
            if res:
                diag.append(res.to_dict())
            else:
                diag.append({
                    "direction": d,
                    "direction_name": DIRECTION_NAMES[d],
                    "fused_count": 0,
                    "continuous_estimate": 0.0,
                    "contributing_sources": [],
                    "outlier_sources": [],
                    "raw_counts": {},
                    "effective_weights": {},
                    "agreement_variance": 0.0,
                    "is_fallback": True,
                    "timestamp": 0.0
                })
        return diag
