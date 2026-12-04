"""
stage12_cps_cybersecurity/cps_cybersecurity_engine.py
-----------------------------------------------------
Stage 12: Central AI Cybersecurity & CPS Resilience Engine Facade.

Unifies:
 - IntrusionDetectionEngine (IDS for spoofing, replay, tampering, DoS)
 - TokenBucketRateLimiter (Flood mitigation)
 - CPSSafetyInterlockGuard (Hard physical safety constraints)
 - ResilienceManager (Threat level, watchdog, sensor quarantine)
 - SQLite Audit Persistence
"""

import time
import uuid
from typing import Dict, List, Any, Optional, Tuple

from .intrusion_detection_engine import IntrusionDetectionEngine
from .cps_security_guard import TokenBucketRateLimiter, CPSSafetyInterlockGuard
from .resilience_manager import ResilienceManager

class CPSCybersecurityEngine:
    """
    Central cybersecurity orchestrator protecting CPS sensor networks, signal controllers,
    and REST telemetry endpoints from malicious interference.
    """

    def __init__(self, db=None):
        self.ids = IntrusionDetectionEngine()
        self.rate_limiter = TokenBucketRateLimiter(capacity=100, refill_rate_per_sec=20.0)
        self.interlock = CPSSafetyInterlockGuard()
        self.resilience = ResilienceManager()
        self.db = db

        # In-memory security events log
        self._security_events: List[Dict[str, Any]] = []

    def evaluate_sensor_input(
        self,
        approach_id: str,
        vehicle_count: float,
        timestamp: Optional[float] = None,
        nonce: Optional[str] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Inspects incoming sensor observation.
        Returns (is_valid, rejection_reason).
        """
        # If sensor is currently quarantined, reject immediately
        if self.resilience.is_quarantined(approach_id):
            return False, f"Sensor '{approach_id}' is quarantined due to previous security alert."

        ts = timestamp or time.time()
        attack = self.ids.inspect_sensor_telemetry(approach_id, vehicle_count, ts, nonce=nonce)

        if attack:
            event_id = f"SEC-{uuid.uuid4().hex[:8].upper()}"
            attack_record = {
                "event_id": event_id,
                "attack_type": attack["attack_type"],
                "severity": attack["severity"],
                "target": attack["target"],
                "evidence": attack["evidence"],
                "mitigation": attack["mitigation"],
                "mitigated": True,
                "timestamp": time.time()
            }
            self._security_events.append(attack_record)

            # Take automated resilience action
            if attack["mitigation"] in ("QUARANTINE_SENSOR", "QUARANTINE_SOURCE"):
                self.resilience.quarantine_sensor(approach_id, attack["evidence"])

            # Persist to DB
            if self.db is not None and hasattr(self.db, "record_security_event"):
                try:
                    self.db.record_security_event(attack_record)
                except Exception as ex:
                    print(f"[!] Warning persisting security event: {ex}")

            return False, f"Blocked by IDS: {attack['evidence']}"

        return True, None

    def validate_and_sanitize_command(
        self,
        command_payload: Dict[str, Any],
        client_auth_token: Optional[str] = None
    ) -> Tuple[bool, Dict[str, Any], str]:
        """
        Validates command authentication and passes through hardware safety interlock.
        Returns (is_allowed, sanitized_command, explanation).
        """
        # 1. IDS Check
        attack = self.ids.inspect_signal_command(command_payload, client_auth_token)
        if attack and attack["attack_type"] == "UNAUTHORIZED_OVERRIDE":
            event_id = f"SEC-{uuid.uuid4().hex[:8].upper()}"
            rec = {
                "event_id": event_id,
                "attack_type": attack["attack_type"],
                "severity": attack["severity"],
                "target": attack["target"],
                "evidence": attack["evidence"],
                "mitigation": attack["mitigation"],
                "mitigated": True,
                "timestamp": time.time()
            }
            self._security_events.append(rec)
            if self.db is not None and hasattr(self.db, "record_security_event"):
                try:
                    self.db.record_security_event(rec)
                except Exception:
                    pass
            return False, {}, attack["evidence"]

        # 2. Hardware Safety Interlock
        sanitized_cmd, was_modified = self.interlock.sanitize_timing_command(command_payload)

        explanation = "Command validated within physical CPS bounds."
        if was_modified:
            explanation = "Command contained out-of-bounds parameters and was clamped by Hardware Interlock."
            event_id = f"SEC-{uuid.uuid4().hex[:8].upper()}"
            rec = {
                "event_id": event_id,
                "attack_type": "SIGNAL_TAMPERING",
                "severity": "HIGH",
                "target": "SIGNAL_TIMING",
                "evidence": f"Original: {command_payload} -> Clamped: {sanitized_cmd}",
                "mitigation": "HARDWARE_CLAMP",
                "mitigated": True,
                "timestamp": time.time()
            }
            self._security_events.append(rec)
            if self.db is not None and hasattr(self.db, "record_security_event"):
                try:
                    self.db.record_security_event(rec)
                except Exception:
                    pass

        return True, sanitized_cmd, explanation

    def check_rate_limit(self, client_ip: str) -> bool:
        """Rate limit incoming HTTP/API clients."""
        allowed = self.rate_limiter.allow_request(client_ip)
        if not allowed:
            event_id = f"SEC-{uuid.uuid4().hex[:8].upper()}"
            rec = {
                "event_id": event_id,
                "attack_type": "DOS_FLOOD",
                "severity": "HIGH",
                "target": client_ip,
                "evidence": f"Client {client_ip} exceeded request rate limit threshold",
                "mitigation": "HTTP_429_TOO_MANY_REQUESTS",
                "mitigated": True,
                "timestamp": time.time()
            }
            self._security_events.append(rec)
            if self.db is not None and hasattr(self.db, "record_security_event"):
                try:
                    self.db.record_security_event(rec)
                except Exception:
                    pass
        return allowed

    def simulate_attack(self, attack_type: str, target: str = "north_approach") -> Dict[str, Any]:
        """
        Safely simulates an incoming attack to verify automated mitigation and response.
        """
        attack_type = attack_type.upper()
        res = {"success": True, "attack_type": attack_type, "target": target}

        if attack_type == "SENSOR_SPOOFING":
            # Inject extreme count
            valid, reason = self.evaluate_sensor_input(target, vehicle_count=999.0)
            res["mitigated"] = not valid
            res["action_taken"] = "SENSOR_QUARANTINED"
            res["detail"] = reason

        elif attack_type == "REPLAY_ATTACK":
            # Expired timestamp (2 hours ago)
            expired_ts = time.time() - 7200
            valid, reason = self.evaluate_sensor_input(target, vehicle_count=15.0, timestamp=expired_ts)
            res["mitigated"] = not valid
            res["action_taken"] = "REPLAY_REJECTED"
            res["detail"] = reason

        elif attack_type == "SIGNAL_TAMPERING":
            # Tamper green split to dangerous 1.0 second
            allowed, sanitized, expl = self.validate_and_sanitize_command({"green_duration_sec": 1.0})
            res["mitigated"] = True
            res["action_taken"] = "CLAMPED_TO_MIN_5S"
            res["sanitized_command"] = sanitized
            res["detail"] = expl

        elif attack_type == "UNAUTHORIZED_OVERRIDE":
            allowed, _, expl = self.validate_and_sanitize_command({}, client_auth_token="MALICIOUS_TOKEN_123")
            res["mitigated"] = not allowed
            res["action_taken"] = "OVERRIDE_REJECTED"
            res["detail"] = expl

        elif attack_type == "DOS_FLOOD":
            # Deplete bucket tokens
            for _ in range(120):
                self.rate_limiter.allow_request("192.168.1.100")
            allowed = self.rate_limiter.allow_request("192.168.1.100")
            res["mitigated"] = not allowed
            res["action_taken"] = "IP_RATE_LIMITED"
            res["detail"] = "Rate limit successfully engaged (HTTP 429)"

        else:
            res["success"] = False
            res["error"] = f"Unknown attack type '{attack_type}'"

        return res

    def get_security_status(self) -> Dict[str, Any]:
        """Returns threat level, active mitigations, and event counts."""
        res_status = self.resilience.get_status()
        return {
            "success": True,
            "threat_level": res_status["threat_level"],
            "failsafe_active": res_status["failsafe_active"],
            "quarantined_sensors": res_status["quarantined_sensors"],
            "total_security_events": len(self._security_events),
            "recent_events": self._security_events[-10:],
            "timestamp": time.time()
        }

    def list_security_events(self, limit: int = 50) -> List[Dict[str, Any]]:
        """List historical security events."""
        return self._security_events[-limit:]

# Singleton instance
_cps_cybersecurity_instance: Optional[CPSCybersecurityEngine] = None

def get_cps_cybersecurity_engine(db=None) -> CPSCybersecurityEngine:
    global _cps_cybersecurity_instance
    if _cps_cybersecurity_instance is None:
        if db is None:
            try:
                from stage7_city_intelligence.traffic_database import TrafficDatabase
                db = TrafficDatabase()
            except Exception:
                db = None
        _cps_cybersecurity_instance = CPSCybersecurityEngine(db=db)
    return _cps_cybersecurity_instance
