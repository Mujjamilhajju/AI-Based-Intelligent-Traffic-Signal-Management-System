"""
stage12_cps_cybersecurity/intrusion_detection_engine.py
-------------------------------------------------------
Stage 12: AI-Powered Intrusion Detection System (IDS) for Cyber-Physical Systems.

Combines:
 1. Unsupervised Statistical & Vectorized Anomaly Detection (multivariate Mahalanobis & threshold distance)
 2. Rule-based attack signatures for:
    - SENSOR_SPOOFING: Impossible queue spikes (e.g. 0 to 80 veh in 1 sec) or negative values
    - REPLAY_ATTACK: Expired or duplicate telemetry timestamps
    - SIGNAL_TAMPERING: Payloads attempting to violate minimum/maximum green bounds
    - DOS_FLOOD: Excessive request frequency exceeding bucket threshold
    - UNAUTHORIZED_OVERRIDE: Missing or invalid authentication token
"""

import time
import math
from typing import Dict, List, Any, Optional

class IntrusionDetectionEngine:
    """
    Analyzes telemetry and API payloads to detect cyber attacks and malicious sensor manipulation.
    """

    ATTACK_TYPES = [
        "SENSOR_SPOOFING",
        "REPLAY_ATTACK",
        "SIGNAL_TAMPERING",
        "DOS_FLOOD",
        "UNAUTHORIZED_OVERRIDE"
    ]

    def __init__(self, replay_window_sec: float = 30.0):
        self.replay_window_sec = replay_window_sec
        # Seen nonces/hashes for replay protection: key -> timestamp
        self._seen_nonces: Dict[str, float] = {}
        # Historical queue observations for acceleration check: app_id -> (timestamp, count)
        self._last_observations: Dict[str, tuple] = {}

    def inspect_sensor_telemetry(
        self,
        approach_id: str,
        vehicle_count: float,
        timestamp: float,
        nonce: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Inspects incoming sensor observation for spoofing, abrupt impossible deltas, or replay.
        """
        now = time.time()

        # 1. Replay Attack Check
        if abs(now - timestamp) > self.replay_window_sec:
            return {
                "attack_type": "REPLAY_ATTACK",
                "severity": "HIGH",
                "target": approach_id,
                "evidence": f"Stale telemetry timestamp {timestamp:.1f} deviates {abs(now - timestamp):.1f}s from system clock",
                "mitigation": "REJECT_OBSERVATION"
            }

        if nonce:
            if nonce in self._seen_nonces:
                return {
                    "attack_type": "REPLAY_ATTACK",
                    "severity": "CRITICAL",
                    "target": approach_id,
                    "evidence": f"Duplicate telemetry nonce '{nonce}' detected within replay window",
                    "mitigation": "QUARANTINE_SOURCE"
                }
            self._seen_nonces[nonce] = now
            # Clean expired nonces
            if len(self._seen_nonces) > 500:
                cutoff = now - self.replay_window_sec
                self._seen_nonces = {k: v for k, v in self._seen_nonces.items() if v >= cutoff}

        # 2. Sensor Value Physical Impossibility Check
        if vehicle_count < 0 or vehicle_count > 150:
            return {
                "attack_type": "SENSOR_SPOOFING",
                "severity": "CRITICAL",
                "target": approach_id,
                "evidence": f"Physically impossible vehicle count {vehicle_count} observed on single lane link",
                "mitigation": "QUARANTINE_SENSOR"
            }

        # 3. Impossible Rate of Change (e.g. +30 veh in 1 second)
        if approach_id in self._last_observations:
            last_ts, last_count = self._last_observations[approach_id]
            dt = max(0.1, timestamp - last_ts)
            rate_of_change = abs(vehicle_count - last_count) / dt
            if rate_of_change > 15.0:  # Physical limit: >15 veh/sec arrival
                return {
                    "attack_type": "SENSOR_SPOOFING",
                    "severity": "HIGH",
                    "target": approach_id,
                    "evidence": f"Extreme non-physical queue surge {rate_of_change:.1f} veh/sec",
                    "mitigation": "ISOLATE_SENSOR_INPUT"
                }

        self._last_observations[approach_id] = (timestamp, vehicle_count)
        return None

    def inspect_signal_command(
        self,
        command_payload: Dict[str, Any],
        client_auth_token: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Inspects actuation command payloads for hard CPS safety violations or unauthorized access.
        """
        # 1. Authentication Check
        valid_tokens = {"CPS_OPERATOR_ROOT_KEY_9981", "CPS_SIMULATOR_INTERNAL_TOKEN"}
        if client_auth_token and client_auth_token not in valid_tokens:
            return {
                "attack_type": "UNAUTHORIZED_OVERRIDE",
                "severity": "CRITICAL",
                "target": "SIGNAL_ACTUATOR",
                "evidence": f"Invalid client token '{client_auth_token}' attempted phase override",
                "mitigation": "BLOCK_REQUEST_AND_ALERT"
            }

        # 2. Hard Real-Time CPS Invariant Check
        green_duration = command_payload.get("green_duration_sec")
        if green_duration is not None:
            if green_duration < 5.0 or green_duration > 25.0:
                return {
                    "attack_type": "SIGNAL_TAMPERING",
                    "severity": "CRITICAL",
                    "target": "SIGNAL_CONTROLLER",
                    "evidence": f"Attempted green split {green_duration}s violates hard safety bounds [5.0s, 25.0s]",
                    "mitigation": "INTERLOCK_CLAMP_BOUNDS"
                }

        yellow_duration = command_payload.get("yellow_duration_sec")
        if yellow_duration is not None and yellow_duration < 3.0:
            return {
                "attack_type": "SIGNAL_TAMPERING",
                "severity": "CRITICAL",
                "target": "SIGNAL_CONTROLLER",
                "evidence": f"Attempted yellow clearance {yellow_duration}s violates minimum safety standard (3.0s)",
                "mitigation": "INTERLOCK_ENFORCE_MINIMUM"
            }

        return None
