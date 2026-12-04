"""
sensor_simulator.py
--------------------
Cyber-Physical System (CPS) Multi-Modal Sensor Simulator & Input Validation Layer.

Stage 2 Architecture:
  1. Multi-Modal Physical Sensors:
     - Inductive Loop Detectors (ILD): Magnetic pavement induction (10 Hz, 95% baseline accuracy).
     - Infrared Sensors (IR): Active/passive optical beam profiling (5 Hz, 88% baseline accuracy).
     - Ultrasonic Sensors (US): Acoustic pulse-echo distance profiling (2 Hz, 82% baseline accuracy).
  2. Four-Direction Lane-Wise Sensing:
     - Approach 0: North
     - Approach 1: East
     - Approach 2: South
     - Approach 3: West
  3. Realistic Perturbation Models:
     - Tailgating occlusion (IR)
     - Environmental acoustic scatter & multipath (US)
     - Low-frequency inductive drift (ILD)
  4. Fault Injection & Scenario Presets:
     - Sensor disconnection per channel/direction
     - Traffic scenarios: Normal, Moderate, Heavy
     - Stale telemetry & communication freeze
     - Corrupted / out-of-bounds queue lengths
  5. Strict Data Provenance:
     - Every reading explicitly tagged with `is_simulated = True`.
  6. 100% Backward Compatibility with Stage 1 controllers and test suites.
"""

import time
import math
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any

# CPS Physical Limits
MAX_VALID_QUEUE_LEN = 50   # Physical capacity limit of an approach lane
STALE_THRESHOLD_SEC = 3.0  # Max acceptable age of sensor telemetry before marking STALE

DIRECTION_NAMES = ["North", "East", "South", "West"]

# Sensor Modalities
SENSOR_INDUCTIVE_LOOP = "inductive_loop"
SENSOR_INFRARED = "infrared"
SENSOR_ULTRASONIC = "ultrasonic"

ALL_SENSOR_TYPES = [SENSOR_INDUCTIVE_LOOP, SENSOR_INFRARED, SENSOR_ULTRASONIC]

# Baseline Reliability Ratings (Empirical CPS Standards)
DEFAULT_RELIABILITY = {
    SENSOR_INDUCTIVE_LOOP: 0.95,
    SENSOR_INFRARED: 0.88,
    SENSOR_ULTRASONIC: 0.82
}

# Default Sampling Rates (Hz)
DEFAULT_FREQUENCIES = {
    SENSOR_INDUCTIVE_LOOP: 10.0,
    SENSOR_INFRARED: 5.0,
    SENSOR_ULTRASONIC: 2.0
}

# Pre-calibrated Traffic Scenarios (Base queue counts per approach [N, E, S, W])
TRAFFIC_SCENARIOS = {
    "NORMAL": [4, 6, 5, 4],
    "MODERATE": [10, 14, 9, 11],
    "HEAVY": [22, 28, 20, 25]
}


@dataclass
class SensorReading:
    """
    Standardized Telemetry Packet for a Single CPS Sensor Channel.
    Explicitly indicates simulated provenance for Cyber-Physical System compliance.
    """
    sensor_type: str              # SENSOR_INDUCTIVE_LOOP, SENSOR_INFRARED, SENSOR_ULTRASONIC
    direction: int                # 0=North, 1=East, 2=South, 3=West
    direction_name: str           # "North", "East", "South", "West"
    count: int                    # Detected integer vehicle count
    raw_value: float              # Continuous reading before quantization
    timestamp: float              # Unix epoch timestamp
    frequency_hz: float           # Sensor sampling rate in Hz
    reliability: float            # Intrinsic channel reliability (0.0 - 1.0)
    is_simulated: bool = True     # MANDATORY: Explicitly identifies simulated data
    is_healthy: bool = True       # Channel operating normally
    fault_code: str = "NOMINAL"   # NOMINAL, DISCONNECTED, STALE, CORRUPTED, OUT_OF_BOUNDS

    def to_dict(self) -> Dict[str, Any]:
        return {
            "sensor_type": self.sensor_type,
            "direction": self.direction,
            "direction_name": self.direction_name,
            "count": self.count,
            "raw_value": round(self.raw_value, 2),
            "timestamp": round(self.timestamp, 3),
            "frequency_hz": self.frequency_hz,
            "reliability": round(self.reliability, 3),
            "is_simulated": self.is_simulated,
            "is_healthy": self.is_healthy,
            "fault_code": self.fault_code
        }


class SensorSimulator:
    """
    Multi-Modal Cyber-Physical Sensor Simulator.
    Simulates Inductive Loops, Infrared, and Ultrasonic sensors across all 4 directions
    with realistic physical noise, configurable rates, fault injection, and telemetry validation.
    Maintains 100% backward compatibility with existing Stage 1 controllers.
    """

    def __init__(self, seed: Optional[int] = 42):
        if seed is not None:
            self._rng = random.Random(seed)
        else:
            self._rng = random.Random()

        # Primary vehicle queue counts per approach: [N, E, S, W]
        self._counts = [0, 0, 0, 0]

        # Vehicle classification counts
        self.classified_counts = {
            "Car": 0,
            "Bus": 0,
            "Truck": 0,
            "Motorcycle": 0,
            "Emergency": 0
        }

        # Emergency vehicle presence per approach
        self._emergency_detected = [False, False, False, False]

        # Approach-level hardware health (Legacy compatibility)
        self.sensor_health = [True, True, True, True]  # [N, E, S, W]
        self.camera_cv_active = True

        # Fault Injection Flags
        self.simulated_failure = False        # Hardware disconnection
        self.simulate_stale = False           # Telemetry freeze
        self.simulate_corrupted_value = False # Out-of-bounds queue count

        # CPS Telemetry Integrity Metadata
        self.last_update_timestamp = time.time()
        self.stale_detected = False
        self.corrupted_detected = False
        self.active_fault_reason = "None — Subsystems Nominal"

        # --- Stage 2 Multi-Sensor Extensions ---
        self.current_scenario: str = "NORMAL"
        self.sensor_frequencies: Dict[str, float] = dict(DEFAULT_FREQUENCIES)
        self.sensor_reliabilities: Dict[str, float] = dict(DEFAULT_RELIABILITY)

        # Fine-grained channel health matrix: [sensor_type][direction] -> bool
        self.channel_health: Dict[str, List[bool]] = {
            st: [True, True, True, True] for st in ALL_SENSOR_TYPES
        }

        # Last generated multi-modal sensor readings
        self.latest_readings: Dict[str, List[SensorReading]] = {
            st: [] for st in ALL_SENSOR_TYPES
        }

        # Channel failure reasons
        self.channel_fault_codes: Dict[str, List[str]] = {
            st: ["NOMINAL"] * 4 for st in ALL_SENSOR_TYPES
        }

    # -------------------------------------------------------------------------
    # Configuration & Scenario APIs (Stage 2)
    # -------------------------------------------------------------------------

    def set_sensor_frequency(self, sensor_type: str, frequency_hz: float):
        """Configure sampling frequency for a specific sensor type."""
        if sensor_type in self.sensor_frequencies:
            self.sensor_frequencies[sensor_type] = max(0.1, float(frequency_hz))

    def get_sensor_frequency(self, sensor_type: str) -> float:
        return self.sensor_frequencies.get(sensor_type, 1.0)

    def set_scenario(self, scenario_name: str):
        """Set traffic scenario preset: 'NORMAL', 'MODERATE', or 'HEAVY'."""
        key = scenario_name.upper()
        if key in TRAFFIC_SCENARIOS:
            self.current_scenario = key
            self._counts = list(TRAFFIC_SCENARIOS[key])

    def disconnect_sensor(self, sensor_type: str, direction: int):
        """Simulate physical disconnection or power failure on a specific sensor channel."""
        if sensor_type in self.channel_health and 0 <= direction < 4:
            self.channel_health[sensor_type][direction] = False
            self.channel_fault_codes[sensor_type][direction] = "DISCONNECTED"

    def reconnect_sensor(self, sensor_type: str, direction: int):
        """Restore a previously disconnected sensor channel to nominal operation."""
        if sensor_type in self.channel_health and 0 <= direction < 4:
            self.channel_health[sensor_type][direction] = True
            self.channel_fault_codes[sensor_type][direction] = "NOMINAL"

    def get_channel_health(self, sensor_type: str, direction: int) -> bool:
        """Returns True if the specific sensor type and approach channel is healthy."""
        if sensor_type in self.channel_health and 0 <= direction < 4:
            return self.channel_health[sensor_type][direction]
        return False

    def get_all_channel_health(self) -> Dict[str, List[bool]]:
        """Returns deep copy of current sensor channel health matrix."""
        return {st: list(self.channel_health[st]) for st in ALL_SENSOR_TYPES}

    # -------------------------------------------------------------------------
    # Realistic Sensor Reading Synthesis (Stage 2)
    # -------------------------------------------------------------------------

    def _generate_noisy_count(self, base_count: int, sensor_type: str) -> Tuple[int, float]:
        """
        Synthesize realistic physical sensor readings with modality-specific noise:
          - Inductive Loop: High precision magnetic profiling (+-5% stddev, slight quantization)
          - Infrared: Optical occlusion / tailgating miscounts (+-10% stddev)
          - Ultrasonic: Multipath reflections & acoustic spread (+-15% stddev)
        """
        if base_count <= 0:
            return 0, 0.0

        if sensor_type == SENSOR_INDUCTIVE_LOOP:
            # Low noise, slight inductive drift
            noise = self._rng.gauss(0.0, max(0.3, base_count * 0.05))
        elif sensor_type == SENSOR_INFRARED:
            # Moderate noise, occasional undercount due to tailgating occlusion
            occlusion_bias = -0.5 if base_count > 6 else 0.0
            noise = self._rng.gauss(occlusion_bias, max(0.5, base_count * 0.10))
        elif sensor_type == SENSOR_ULTRASONIC:
            # Acoustic scatter, higher variance
            noise = self._rng.gauss(0.0, max(0.8, base_count * 0.15))
        else:
            noise = 0.0

        raw_val = max(0.0, base_count + noise)
        int_val = int(round(raw_val))
        return int_val, raw_val

    def generate_multi_sensor_readings(
        self,
        base_counts: Optional[List[int]] = None,
        current_time: Optional[float] = None
    ) -> Dict[str, List[SensorReading]]:
        """
        Generate synchronized multi-sensor readings for all 4 directions across
        Inductive Loop, Infrared, and Ultrasonic sensors.
        Every packet is explicitly stamped with `is_simulated = True`.
        """
        now = time.time() if current_time is None else current_time
        if base_counts is None:
            base_counts = list(self._counts)

        readings_by_type: Dict[str, List[SensorReading]] = {st: [] for st in ALL_SENSOR_TYPES}

        for st in ALL_SENSOR_TYPES:
            freq = self.sensor_frequencies.get(st, 5.0)
            base_rel = self.sensor_reliabilities.get(st, 0.90)

            for d in range(4):
                dir_name = DIRECTION_NAMES[d]
                is_chan_healthy = self.channel_health[st][d]

                # Check global legacy failure injection
                if self.simulated_failure and d in (0, 3):
                    is_chan_healthy = False

                if not is_chan_healthy:
                    reading = SensorReading(
                        sensor_type=st,
                        direction=d,
                        direction_name=dir_name,
                        count=0,
                        raw_value=0.0,
                        timestamp=now,
                        frequency_hz=freq,
                        reliability=0.0,
                        is_simulated=True,
                        is_healthy=False,
                        fault_code=self.channel_fault_codes[st][d] if self.channel_fault_codes[st][d] != "NOMINAL" else "DISCONNECTED"
                    )
                elif self.simulate_stale:
                    # Stale telemetry reading with past timestamp
                    stale_time = now - 10.0
                    reading = SensorReading(
                        sensor_type=st,
                        direction=d,
                        direction_name=dir_name,
                        count=base_counts[d],
                        raw_value=float(base_counts[d]),
                        timestamp=stale_time,
                        frequency_hz=freq,
                        reliability=0.20,
                        is_simulated=True,
                        is_healthy=False,
                        fault_code="STALE"
                    )
                elif self.simulate_corrupted_value and d in (1, 2):
                    # Corrupted out-of-bounds readings
                    bad_count = -5 if d == 1 else 120
                    reading = SensorReading(
                        sensor_type=st,
                        direction=d,
                        direction_name=dir_name,
                        count=bad_count,
                        raw_value=float(bad_count),
                        timestamp=now,
                        frequency_hz=freq,
                        reliability=0.0,
                        is_simulated=True,
                        is_healthy=False,
                        fault_code="OUT_OF_BOUNDS"
                    )
                else:
                    # Nominal noisy reading
                    cnt, raw = self._generate_noisy_count(base_counts[d], st)
                    reading = SensorReading(
                        sensor_type=st,
                        direction=d,
                        direction_name=dir_name,
                        count=cnt,
                        raw_value=raw,
                        timestamp=now,
                        frequency_hz=freq,
                        reliability=base_rel,
                        is_simulated=True,
                        is_healthy=True,
                        fault_code="NOMINAL"
                    )

                readings_by_type[st].append(reading)

        self.latest_readings = readings_by_type
        return readings_by_type

    def get_sensor_readings(
        self,
        direction: Optional[int] = None,
        sensor_type: Optional[str] = None
    ) -> List[SensorReading]:
        """Query currently cached multi-sensor readings with optional direction or modality filter."""
        results: List[SensorReading] = []
        types_to_check = [sensor_type] if sensor_type in ALL_SENSOR_TYPES else ALL_SENSOR_TYPES

        for st in types_to_check:
            readings = self.latest_readings.get(st, [])
            for r in readings:
                if direction is None or r.direction == direction:
                    results.append(r)
        return results

    # -------------------------------------------------------------------------
    # Legacy Backward Compatibility APIs (Stage 1 Preservation)
    # -------------------------------------------------------------------------

    def toggle_sensor_failure(self):
        """Simulate physical sensor disconnection on North & West approaches."""
        self.simulated_failure = not self.simulated_failure
        if self.simulated_failure:
            self.sensor_health[0] = False
            self.sensor_health[3] = False
            self.disconnect_sensor(SENSOR_INDUCTIVE_LOOP, 0)
            self.disconnect_sensor(SENSOR_INDUCTIVE_LOOP, 3)
            self.disconnect_sensor(SENSOR_INFRARED, 0)
            self.disconnect_sensor(SENSOR_INFRARED, 3)
            self.disconnect_sensor(SENSOR_ULTRASONIC, 0)
            self.disconnect_sensor(SENSOR_ULTRASONIC, 3)
            self.active_fault_reason = "HARDWARE DISCONNECTION: North and West sensors offline"
        else:
            self.sensor_health = [True, True, True, True]
            for st in ALL_SENSOR_TYPES:
                self.channel_health[st] = [True, True, True, True]
                self.channel_fault_codes[st] = ["NOMINAL"] * 4
            self.active_fault_reason = "None — Subsystems Nominal"
        return self.simulated_failure

    def toggle_stale_telemetry(self):
        """Simulate communication freeze causing telemetry to become stale."""
        self.simulate_stale = not self.simulate_stale
        if not self.simulate_stale:
            self.last_update_timestamp = time.time()
            self.stale_detected = False
            self.active_fault_reason = "None — Subsystems Nominal"
        else:
            # Force last update into the past
            self.last_update_timestamp = time.time() - 10.0
        return self.simulate_stale

    def toggle_corrupted_inputs(self):
        """Simulate transmission corruption injecting impossible sensor values."""
        self.simulate_corrupted_value = not self.simulate_corrupted_value
        return self.simulate_corrupted_value

    def toggle_camera_cv(self):
        """Toggle Computer Vision (CV) redundant secondary detection."""
        self.camera_cv_active = not self.camera_cv_active
        return self.camera_cv_active

    def update(self, vehicles, cv_counts=None, current_sim_time=None):
        """
        Poll physical vehicles, validate integrity, and generate multi-sensor telemetry.
        Preserves 100% of Stage 1 logic and contracts.
        """
        now = time.time() if current_sim_time is None else current_sim_time

        # Stale telemetry check
        if self.simulate_stale:
            if now - self.last_update_timestamp > STALE_THRESHOLD_SEC:
                self.stale_detected = True
                self.active_fault_reason = "COMMUNICATION STALE: Sensor heartbeat expired (> 3.0s)"
        else:
            self.last_update_timestamp = now
            self.stale_detected = False

        self._counts = [0, 0, 0, 0]
        self._emergency_detected = [False, False, False, False]
        self.classified_counts = {"Car": 0, "Bus": 0, "Truck": 0, "Motorcycle": 0, "Emergency": 0}

        for v in vehicles:
            if v.waiting:
                self._counts[v.direction] += 1
                self.classified_counts[v.vtype] = self.classified_counts.get(v.vtype, 0) + 1

            if getattr(v, 'is_emergency', False) and not v.passed and not v.done:
                self._emergency_detected[v.direction] = True

        # Inject Corrupted / Out-of-Bounds values if fault is active
        if self.simulate_corrupted_value:
            self._counts[1] = -5    # Impossible negative queue on East
            self._counts[2] = 120   # Impossible saturated count on South
            self.corrupted_detected = True
            self.active_fault_reason = "OUT-OF-BOUNDS FAULT: Invalid sensor readings (E: -5, S: 120)"
        else:
            self.corrupted_detected = False

        # Verify Input Range Validity (CPS Safety Barrier)
        for d in range(4):
            val = self._counts[d]
            if val < 0 or val > MAX_VALID_QUEUE_LEN:
                self.corrupted_detected = True
                self.active_fault_reason = f"INPUT ANOMALY: Direction {d} reported invalid count {val}"

        # Redundancy Sensor Fusion: If physical sensor offline but CV is active, use CV
        if self.simulated_failure:
            if self.camera_cv_active and cv_counts is not None and sum(cv_counts) > 0:
                self._counts[0] = cv_counts[0]
                self._counts[3] = cv_counts[3]
            elif not self.camera_cv_active:
                self._counts[0] = 0
                self._counts[3] = 0

        # Synchronize multi-modal sensor readings with current approach queues
        self.generate_multi_sensor_readings(base_counts=self._counts, current_time=now)

    def get_count(self, direction: int) -> int:
        return self._counts[direction]

    def get_all_counts(self) -> List[int]:
        return list(self._counts)

    def is_emergency_active(self, direction: int) -> bool:
        return self._emergency_detected[direction]

    def get_emergency_directions(self) -> List[int]:
        return [d for d in range(4) if self._emergency_detected[d]]

    def get_density(self, direction: int, max_queue: int = 15) -> float:
        val = max(0, min(self._counts[direction], max_queue))
        return min(val / max_queue, 1.0)

    def get_all_densities(self, max_queue: int = 15) -> List[float]:
        return [self.get_density(d, max_queue) for d in range(4)]

    def is_healthy(self) -> bool:
        """Returns True if sensors are functional, fresh, and within valid numerical bounds."""
        return (
            all(self.sensor_health) and
            not self.stale_detected and
            not self.corrupted_detected and
            not self.simulated_failure
        )
