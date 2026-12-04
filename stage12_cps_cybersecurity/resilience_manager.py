"""
stage12_cps_cybersecurity/resilience_manager.py
-----------------------------------------------
Stage 12: CPS Resilience & Graceful Degradation Manager.

Manages:
 1. Threat Levels:
    - NORMAL: Full AI and adaptive control active
    - ELEVATED: Suspicious activity detected; heightened telemetry audit
    - ATTACK_DETECTED: Active attack mitigated; compromised sensors quarantined
    - FAILSAFE_FALLBACK: Hardware-isolated fixed-time fallback matrix (15s equal splits)
 2. Sensor Quarantine Table: Isolates malicious sensor feeds
 3. Heartbeat Watchdog: Monitors controller processes and triggers automated fallback if unresponsive
"""

import time
from typing import Dict, List, Any, Set

class ResilienceManager:
    """
    Coordinates CPS fault containment, dynamic sensor isolation, and fail-safe transitions.
    """

    STATES = ["NORMAL", "ELEVATED", "ATTACK_DETECTED", "FAILSAFE_FALLBACK"]

    def __init__(self, watchdog_timeout_sec: float = 5.0):
        self.watchdog_timeout_sec = watchdog_timeout_sec
        self.current_threat_level = "NORMAL"
        self._quarantined_sensors: Set[str] = set()
        self._heartbeats: Dict[str, float] = {}

    def report_heartbeat(self, component_name: str):
        """Record a heartbeat timestamp for a CPS subsystem."""
        self._heartbeats[component_name] = time.time()

    def check_watchdog(self) -> bool:
        """
        Verifies all critical subsystems are responding within watchdog timeout.
        Returns True if healthy, False if fail-safe fallback triggered.
        """
        now = time.time()
        for comp, last_ts in self._heartbeats.items():
            if (now - last_ts) > self.watchdog_timeout_sec:
                self.trigger_fallback(f"Watchdog timeout on component '{comp}' (dead for {now - last_ts:.1f}s)")
                return False
        return True

    def quarantine_sensor(self, sensor_id: str, reason: str = ""):
        """Isolate a sensor from participating in adaptive split calculations."""
        self._quarantined_sensors.add(sensor_id)
        if self.current_threat_level in ("NORMAL", "ELEVATED"):
            self.current_threat_level = "ATTACK_DETECTED"

    def release_sensor(self, sensor_id: str) -> bool:
        """Release a sensor from quarantine after operator validation."""
        if sensor_id in self._quarantined_sensors:
            self._quarantined_sensors.remove(sensor_id)
            if not self._quarantined_sensors and self.current_threat_level == "ATTACK_DETECTED":
                self.current_threat_level = "NORMAL"
            return True
        return False

    def is_quarantined(self, sensor_id: str) -> bool:
        return sensor_id in self._quarantined_sensors

    def list_quarantined_sensors(self) -> List[str]:
        return sorted(list(self._quarantined_sensors))

    def trigger_fallback(self, reason: str):
        """Immediately transitions system into hard fail-safe fallback."""
        self.current_threat_level = "FAILSAFE_FALLBACK"

    def reset_to_normal(self):
        """Restore normal adaptive operation."""
        self.current_threat_level = "NORMAL"
        self._quarantined_sensors.clear()

    def get_status(self) -> Dict[str, Any]:
        return {
            "threat_level": self.current_threat_level,
            "quarantined_sensors_count": len(self._quarantined_sensors),
            "quarantined_sensors": list(self._quarantined_sensors),
            "failsafe_active": (self.current_threat_level == "FAILSAFE_FALLBACK"),
            "timestamp": time.time()
        }
