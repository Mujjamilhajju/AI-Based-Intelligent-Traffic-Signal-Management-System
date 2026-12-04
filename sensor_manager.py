"""
sensor_manager.py
------------------
Central Cyber-Physical Sensor Manager & Ingestion Gateway.

Responsibilities:
  1. Multi-modal sensor reading collection across 4 intersection directions.
  2. Strict physical bounds & data validity checks (range, NaN, type, capacity).
  3. Continuous freshness monitoring and stale reading detection (< 3.0s threshold).
  4. Dynamic sensor health and availability matrix maintenance.
  5. Anomaly detection (sudden impossible queue rate-of-change, negative values).
  6. Resilient handling of missing, delayed, or corrupt packets.
"""

import time
import math
from typing import Dict, List, Optional, Tuple, Any
from sensor_simulator import (
    SensorReading,
    ALL_SENSOR_TYPES,
    DIRECTION_NAMES,
    SENSOR_INDUCTIVE_LOOP,
    SENSOR_INFRARED,
    SENSOR_ULTRASONIC,
    MAX_VALID_QUEUE_LEN,
    STALE_THRESHOLD_SEC
)

# Anomaly Detection Constraints
MAX_QUEUE_JUMP_PER_SECOND = 20.0  # Max realistic queue surge rate


class ChannelHealthRecord:
    """Tracks running health, failure counters, and latency for a single sensor channel."""
    def __init__(self, sensor_type: str, direction: int):
        self.sensor_type = sensor_type
        self.direction = direction
        self.direction_name = DIRECTION_NAMES[direction]
        self.is_available = True
        self.health_status = "HEALTHY"  # HEALTHY, DEGRADED, STALE, CORRUPTED, OFFLINE
        self.last_valid_count = 0
        self.last_reading_time = 0.0
        self.consecutive_valid_heartbeats = 0
        self.total_packets_received = 0
        self.total_packets_dropped = 0
        self.last_fault_reason = "Nominal"

    def to_dict(self, current_time: float) -> Dict[str, Any]:
        age = round(current_time - self.last_reading_time, 2) if self.last_reading_time > 0 else -1.0
        status = self.health_status
        is_avail = self.is_available
        fault_reason = self.last_fault_reason

        if self.total_packets_received == 0:
            status = "OFFLINE"
            is_avail = False
            fault_reason = "No signal / Uninitialized"
        elif self.last_reading_time > 0 and (current_time - self.last_reading_time) > STALE_THRESHOLD_SEC:
            status = "STALE"
            is_avail = False

        return {
            "sensor_type": self.sensor_type,
            "direction": self.direction,
            "direction_name": self.direction_name,
            "is_available": is_avail,
            "health_status": status,
            "last_valid_count": self.last_valid_count,
            "age_seconds": age,
            "consecutive_valid": self.consecutive_valid_heartbeats,
            "packets_received": self.total_packets_received,
            "packets_dropped": self.total_packets_dropped,
            "last_fault_reason": fault_reason
        }


class SensorManager:
    """
    Central Manager aggregating, validating, and monitoring all physical sensor streams.
    """

    def __init__(
        self,
        stale_threshold_sec: float = STALE_THRESHOLD_SEC,
        max_queue_len: int = MAX_VALID_QUEUE_LEN
    ):
        self.stale_threshold_sec = stale_threshold_sec
        self.max_queue_len = max_queue_len

        # Channel health tracking records: (sensor_type, direction) -> ChannelHealthRecord
        self._channels: Dict[Tuple[str, int], ChannelHealthRecord] = {}
        for st in ALL_SENSOR_TYPES:
            for d in range(4):
                self._channels[(st, d)] = ChannelHealthRecord(st, d)

        # In-memory buffer of latest validated readings: (sensor_type, direction) -> SensorReading
        self._latest_valid_readings: Dict[Tuple[str, int], SensorReading] = {}

        # Telemetry metrics
        self.total_ingested = 0
        self.total_anomalies_detected = 0

    # -------------------------------------------------------------------------
    # Ingestion & Validation
    # -------------------------------------------------------------------------

    def validate_reading(
        self,
        reading: SensorReading,
        current_time: Optional[float] = None
    ) -> Tuple[bool, str]:
        """
        Validate incoming sensor reading against Cyber-Physical constraints:
          1. Sensor type & Direction range.
          2. Physical queue capacity (0 <= count <= MAX_VALID_QUEUE_LEN).
          3. Value integrity (no NaN, no Inf, non-negative).
          4. Data freshness (age <= stale_threshold_sec).
          5. Channel declared health.
        """
        now = time.time() if current_time is None else current_time

        # Direction bounds
        if not (0 <= reading.direction < 4):
            return False, f"INVALID_DIRECTION: {reading.direction}"

        # Modality bounds
        if reading.sensor_type not in ALL_SENSOR_TYPES:
            return False, f"UNKNOWN_SENSOR_TYPE: {reading.sensor_type}"

        # Channel declared health flag
        if not reading.is_healthy or reading.fault_code == "DISCONNECTED":
            return False, f"HARDWARE_FAULT: {reading.fault_code}"

        # Mathematical sanity
        if math.isnan(reading.count) or math.isinf(reading.count):
            return False, "CORRUPTED_VALUE: NaN or Inf count"

        # Non-negative check
        if reading.count < 0:
            return False, f"OUT_OF_BOUNDS: Negative count {reading.count}"

        # Physical capacity barrier
        if reading.count > self.max_queue_len:
            return False, f"CAPACITY_EXCEEDED: Count {reading.count} exceeds maximum {self.max_queue_len}"

        # Data Freshness Check
        reading_age = now - reading.timestamp
        if reading_age > self.stale_threshold_sec:
            return False, f"STALE_TELEMETRY: Age {reading_age:.2f}s exceeds threshold {self.stale_threshold_sec}s"

        # Rate of change anomaly detection against last reading
        key = (reading.sensor_type, reading.direction)
        record = self._channels.get(key)
        if record and record.last_reading_time > 0:
            dt = max(0.01, now - record.last_reading_time)
            jump = abs(reading.count - record.last_valid_count)
            rate = jump / dt
            # If large jump occurs in fractional seconds
            if jump > 15 and rate > MAX_QUEUE_JUMP_PER_SECOND:
                return False, f"RATE_ANOMALY: Jump of {jump} veh in {dt:.2f}s exceeds physical limits"

        return True, "VALID"

    def ingest_reading(
        self,
        reading: SensorReading,
        current_time: Optional[float] = None
    ) -> bool:
        """
        Ingest, validate, and update health status for a single sensor reading.
        """
        now = time.time() if current_time is None else current_time
        self.total_ingested += 1

        key = (reading.sensor_type, reading.direction)
        if key not in self._channels:
            self._channels[key] = ChannelHealthRecord(reading.sensor_type, reading.direction)
        record = self._channels[key]
        record.total_packets_received += 1

        is_valid, reason = self.validate_reading(reading, current_time=now)

        if is_valid:
            record.is_available = True
            record.health_status = "HEALTHY"
            record.last_valid_count = reading.count
            record.last_reading_time = now
            record.consecutive_valid_heartbeats += 1
            record.last_fault_reason = "Nominal"
            self._latest_valid_readings[key] = reading
            return True
        else:
            record.total_packets_dropped += 1
            record.consecutive_valid_heartbeats = 0
            record.last_fault_reason = reason
            self.total_anomalies_detected += 1

            if "STALE" in reason:
                record.health_status = "STALE"
            elif "DISCONNECTED" in reason or "HARDWARE_FAULT" in reason:
                record.health_status = "OFFLINE"
                record.is_available = False
            elif "OUT_OF_BOUNDS" in reason or "CAPACITY_EXCEEDED" in reason:
                record.health_status = "CORRUPTED"
            else:
                record.health_status = "DEGRADED"

            return False

    def ingest_readings_batch(
        self,
        readings_batch: Any,
        current_time: Optional[float] = None
    ) -> int:
        """
        Ingest a batch of readings (accepts either a flat List[SensorReading] or Dict[str, List[SensorReading]]).
        Returns count of successfully validated and stored readings.
        """
        now = time.time() if current_time is None else current_time
        valid_count = 0

        if isinstance(readings_batch, dict):
            for st, r_list in readings_batch.items():
                for r in r_list:
                    if self.ingest_reading(r, current_time=now):
                        valid_count += 1
        elif isinstance(readings_batch, list):
            for r in readings_batch:
                if self.ingest_reading(r, current_time=now):
                    valid_count += 1

        return valid_count

    # -------------------------------------------------------------------------
    # Query & Health APIs
    # -------------------------------------------------------------------------

    def get_latest_reading(self, sensor_type: str, direction: int) -> Optional[SensorReading]:
        """Retrieve most recent validated reading for a specific channel."""
        return self._latest_valid_readings.get((sensor_type, direction))

    def get_valid_readings_for_direction(
        self,
        direction: int,
        current_time: Optional[float] = None
    ) -> List[SensorReading]:
        """
        Retrieve all currently fresh and valid readings for an approach direction.
        Filters out any readings that have become stale since ingestion.
        """
        now = time.time() if current_time is None else current_time
        valid_list: List[SensorReading] = []

        for st in ALL_SENSOR_TYPES:
            r = self._latest_valid_readings.get((st, direction))
            if r is not None:
                # Re-verify freshness at query time
                if (now - r.timestamp) <= self.stale_threshold_sec:
                    valid_list.append(r)

        return valid_list

    def get_direction_availability(
        self,
        direction: int,
        current_time: Optional[float] = None
    ) -> float:
        """
        Calculate operational sensor availability ratio for an approach direction (0.0 to 1.0).
        e.g., 3 healthy sensors out of 3 = 1.0; 2 out of 3 = 0.67.
        """
        now = time.time() if current_time is None else current_time
        total_channels = len(ALL_SENSOR_TYPES)
        if total_channels == 0:
            return 0.0

        operational = 0
        for st in ALL_SENSOR_TYPES:
            rec = self._channels.get((st, direction))
            if rec and rec.is_available and rec.health_status == "HEALTHY":
                if rec.last_reading_time > 0 and (now - rec.last_reading_time) <= self.stale_threshold_sec:
                    operational += 1

        return operational / float(total_channels)

    def get_all_direction_availabilities(
        self,
        current_time: Optional[float] = None
    ) -> Dict[str, float]:
        """Returns availability ratio for all 4 approaches."""
        now = time.time() if current_time is None else current_time
        return {
            DIRECTION_NAMES[d]: round(self.get_direction_availability(d, now), 3)
            for d in range(4)
        }

    def get_sensor_health_matrix(
        self,
        current_time: Optional[float] = None
    ) -> Dict[str, Dict[str, Any]]:
        """
        Comprehensive sensor health matrix serialized for Telemetry API & Dashboard.
        Key format: 'sensor_type/direction_name' -> status payload.
        """
        now = time.time() if current_time is None else current_time
        matrix: Dict[str, Dict[str, Any]] = {}

        for (st, d), rec in self._channels.items():
            key = f"{st}_{rec.direction_name.lower()}"
            matrix[key] = rec.to_dict(now)

        return matrix

    def is_system_healthy(self, current_time: Optional[float] = None) -> bool:
        """
        Returns True if at least one sensor modality is available and fresh on all 4 directions.
        """
        now = time.time() if current_time is None else current_time
        for d in range(4):
            if self.get_direction_availability(d, now) == 0.0:
                return False
        return True

    def reset(self):
        """Reset internal metrics and state."""
        self._latest_valid_readings.clear()
        for rec in self._channels.values():
            rec.is_available = True
            rec.health_status = "HEALTHY"
            rec.last_valid_count = 0
            rec.last_reading_time = 0.0
            rec.consecutive_valid_heartbeats = 0
            rec.total_packets_received = 0
            rec.total_packets_dropped = 0
            rec.last_fault_reason = "Nominal"
        self.total_ingested = 0
        self.total_anomalies_detected = 0
