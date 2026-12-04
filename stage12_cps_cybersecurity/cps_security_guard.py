"""
stage12_cps_cybersecurity/cps_security_guard.py
-----------------------------------------------
Stage 12: CPS Hard Interlock Guard & DoS Rate Limiter.

Features:
 1. Token-Bucket Rate Limiter per IP/Client to mitigate Denial-of-Service (DoS) floods.
 2. Zero-Bypass Hardware Safety Interlock: Clamps timing commands to physical CPS limits:
    - Min Green: 5.0 seconds
    - Max Green: 25.0 seconds
    - Min Yellow: 3.0 seconds
    - Mutual Exclusion: Guarantees conflicting approaches cannot simultaneously hold green.
"""

import time
from typing import Dict, List, Any, Tuple

class TokenBucketRateLimiter:
    """Token bucket rate limiter to prevent API DoS floods."""

    def __init__(self, capacity: int = 60, refill_rate_per_sec: float = 10.0):
        self.capacity = capacity
        self.refill_rate = refill_rate_per_sec
        # client_ip -> (tokens, last_refill_time)
        self._buckets: Dict[str, Tuple[float, float]] = {}

    def allow_request(self, client_ip: str) -> bool:
        """Returns True if request is allowed, False if rate limit exceeded."""
        now = time.time()
        tokens, last_refill = self._buckets.get(client_ip, (self.capacity, now))

        # Refill
        elapsed = now - last_refill
        tokens = min(float(self.capacity), tokens + (elapsed * self.refill_rate))

        if tokens >= 1.0:
            tokens -= 1.0
            self._buckets[client_ip] = (tokens, now)
            return True
        else:
            self._buckets[client_ip] = (tokens, now)
            return False

class CPSSafetyInterlockGuard:
    """
    Deterministic hardware-level safety boundary that wraps all controller actuation.
    """

    MIN_GREEN_S = 5.0
    MAX_GREEN_S = 25.0
    MIN_YELLOW_S = 3.0

    @classmethod
    def sanitize_timing_command(cls, raw_command: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
        """
        Clamps any malicious or out-of-bounds parameters to strictly legal CPS invariants.
        Returns (sanitized_command, was_modified).
        """
        sanitized = dict(raw_command)
        modified = False

        if "green_duration_sec" in sanitized:
            g = float(sanitized["green_duration_sec"])
            clamped_g = max(cls.MIN_GREEN_S, min(cls.MAX_GREEN_S, g))
            if clamped_g != g:
                sanitized["green_duration_sec"] = clamped_g
                modified = True

        if "yellow_duration_sec" in sanitized:
            y = float(sanitized["yellow_duration_sec"])
            if y < cls.MIN_YELLOW_S:
                sanitized["yellow_duration_sec"] = cls.MIN_YELLOW_S
                modified = True

        # Enforce mutual exclusion
        if "phases" in sanitized and isinstance(sanitized["phases"], dict):
            green_count = sum(1 for p in sanitized["phases"].values() if str(p).upper() == "GREEN")
            if green_count > 1:
                # Conflict detected! Force safe single-approach green
                first_key = list(sanitized["phases"].keys())[0]
                sanitized["phases"] = {k: ("GREEN" if k == first_key else "RED") for k in sanitized["phases"]}
                modified = True

        return sanitized, modified
