"""
test_cps_security.py
--------------------
Stage 12: AI Cybersecurity & CPS Resilience Automated Test Suite.

Validates:
 1. SENSOR_SPOOFING: Impossible vehicle counts and non-physical rates of change
 2. REPLAY_ATTACK: Stale timestamps and duplicate nonce rejection
 3. SIGNAL_TAMPERING: Hard physical safety interlocks (5.0s <= G <= 25.0s, yellow >= 3.0s)
 4. DOS_FLOOD: Token-bucket request throttling
 5. UNAUTHORIZED_OVERRIDE: Malicious token rejection
 6. Resilience Manager: Threat state machine & watchdog heartbeat fallback
 7. SQLite database persistence of security audit logs
"""

import unittest
import os
import time

from stage12_cps_cybersecurity.intrusion_detection_engine import IntrusionDetectionEngine
from stage12_cps_cybersecurity.cps_security_guard import TokenBucketRateLimiter, CPSSafetyInterlockGuard
from stage12_cps_cybersecurity.resilience_manager import ResilienceManager
from stage12_cps_cybersecurity.cps_cybersecurity_engine import (
    CPSCybersecurityEngine,
    get_cps_cybersecurity_engine
)
from stage7_city_intelligence.traffic_database import TrafficDatabase

class TestStage12CPSSecurity(unittest.TestCase):

    def setUp(self):
        self.test_db_path = "test_stage12_temp.db"
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
        self.db = TrafficDatabase(db_path=self.test_db_path)
        self.engine = CPSCybersecurityEngine(db=self.db)

    def tearDown(self):
        if os.path.exists(self.test_db_path):
            try:
                os.remove(self.test_db_path)
            except Exception:
                pass

    def test_01_sensor_spoofing_detection(self):
        """Verify that impossible counts and impossible surge rates are blocked and sensor quarantined."""
        # 1. Impossible count (> 150)
        valid, reason = self.engine.evaluate_sensor_input("sensor_north", vehicle_count=999.0)
        self.assertFalse(valid)
        self.assertIn("impossible", reason.lower())
        self.assertTrue(self.engine.resilience.is_quarantined("sensor_north"))

        # 2. Subsequent requests from quarantined sensor are immediately rejected
        valid2, reason2 = self.engine.evaluate_sensor_input("sensor_north", vehicle_count=10.0)
        self.assertFalse(valid2)
        self.assertIn("quarantined", reason2)

        # 3. Release from quarantine
        self.engine.resilience.release_sensor("sensor_north")
        self.assertFalse(self.engine.resilience.is_quarantined("sensor_north"))

    def test_02_replay_attack_mitigation(self):
        """Verify that expired timestamps and reused nonces are detected and rejected."""
        # 1. Stale timestamp (2 hours in past)
        stale_time = time.time() - 7200.0
        valid, reason = self.engine.evaluate_sensor_input("sensor_east", 12.0, timestamp=stale_time)
        self.assertFalse(valid)
        self.assertIn("Stale telemetry", reason)

        # 2. Replay with identical nonce
        now = time.time()
        v1, _ = self.engine.evaluate_sensor_input("sensor_south", 15.0, timestamp=now, nonce="NONCE_UNIQUE_123")
        self.assertTrue(v1)

        # Second attempt with same nonce -> REPLAY DETECTED!
        v2, reason2 = self.engine.evaluate_sensor_input("sensor_south", 15.0, timestamp=now + 1.0, nonce="NONCE_UNIQUE_123")
        self.assertFalse(v2)
        self.assertIn("Duplicate", reason2)

    def test_03_signal_tampering_hardware_interlocks(self):
        """Verify that attempted green < 5s, > 25s, or yellow < 3s are strictly clamped."""
        # 1. Dangerous green duration: 1.0s (under 5s min)
        allowed, sanitized, expl = self.engine.validate_and_sanitize_command({"green_duration_sec": 1.0})
        self.assertTrue(allowed)
        self.assertEqual(sanitized["green_duration_sec"], 5.0)

        # 2. Excessive green duration: 60.0s (over 25s cap)
        allowed, sanitized, expl = self.engine.validate_and_sanitize_command({"green_duration_sec": 60.0})
        self.assertTrue(allowed)
        self.assertEqual(sanitized["green_duration_sec"], 25.0)

        # 3. Dangerous yellow clearance: 1.0s (under 3s min)
        allowed, sanitized, expl = self.engine.validate_and_sanitize_command({"yellow_duration_sec": 1.0})
        self.assertTrue(allowed)
        self.assertEqual(sanitized["yellow_duration_sec"], 3.0)

        # 4. Mutual exclusion violation: attempting two green phases simultaneously
        raw_cmd = {"phases": {"north": "GREEN", "east": "GREEN"}}
        allowed, sanitized, expl = self.engine.validate_and_sanitize_command(raw_cmd)
        greens = sum(1 for p in sanitized["phases"].values() if p == "GREEN")
        self.assertEqual(greens, 1)

    def test_04_dos_flood_rate_limiter(self):
        """Verify token bucket rate limiter throttles clients exceeding capacity."""
        limiter = TokenBucketRateLimiter(capacity=10, refill_rate_per_sec=1.0)
        client_ip = "10.0.0.99"

        # 10 requests allowed
        for _ in range(10):
            self.assertTrue(limiter.allow_request(client_ip))

        # 11th request blocked
        self.assertFalse(limiter.allow_request(client_ip))

    def test_05_unauthorized_override_blocking(self):
        """Verify unauthorized tokens are blocked without executing actuation."""
        allowed, sanitized, expl = self.engine.validate_and_sanitize_command(
            {"green_duration_sec": 15.0}, client_auth_token="BAD_HACKER_TOKEN"
        )
        self.assertFalse(allowed)
        self.assertIn("Invalid client token", expl)

    def test_06_watchdog_and_failsafe_fallback(self):
        """Verify that subsystem heartbeat failure triggers fail-safe fallback."""
        resilience = ResilienceManager(watchdog_timeout_sec=0.2)
        resilience.report_heartbeat("sensor_fusion_subsystem")
        self.assertTrue(resilience.check_watchdog())

        # Wait for timeout
        time.sleep(0.3)
        self.assertFalse(resilience.check_watchdog())
        self.assertEqual(resilience.current_threat_level, "FAILSAFE_FALLBACK")

    def test_07_simulated_attacks_and_database_persistence(self):
        """Verify simulating all 5 attack vectors and persisting security events to SQLite."""
        attacks = ["SENSOR_SPOOFING", "REPLAY_ATTACK", "SIGNAL_TAMPERING", "UNAUTHORIZED_OVERRIDE", "DOS_FLOOD"]
        for atk in attacks:
            res = self.engine.simulate_attack(atk)
            self.assertTrue(res["success"])
            self.assertTrue(res["mitigated"])

        # Check DB records
        events = self.db.get_security_events()
        self.assertGreaterEqual(len(events), 3)

if __name__ == "__main__":
    unittest.main()
