"""
stage7_city_intelligence/tomtom_client.py
-----------------------------------------
Core HTTP Transport & Authentication Client for TomTom Traffic APIs.

Features:
  1. Secure Environment-Variable Credential Ingestion (TOMTOM_API_KEY).
  2. Native Standard Library Networking (urllib.request, zero external dependencies).
  3. Configurable Timeouts, Status Handling (200, 401, 403, 429), and Telemetry.
  4. In-Memory TTL Caching with Explicit Purge/Eviction Capability.
  5. Calibrated Offline Mock Engine for Deterministic Automated Testing & Student Demonstrations.
"""

import os
import json
import time
import math
import hashlib
import urllib.request
import urllib.parse
import urllib.error
import logging
from typing import Dict, List, Optional, Tuple, Any

logger = logging.getLogger("TomTomClient")

ENV_TOMTOM_KEY = "TOMTOM_API_KEY"
DEFAULT_TIMEOUT_SEC = 6.0
DEFAULT_CACHE_TTL_SEC = 120.0  # 2-minute default TTL to preserve quota


def load_env_file(filepath: Optional[str] = None) -> None:
    """Simple parser loading key=value pairs into os.environ if .env exists."""
    if filepath is None:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        filepath = os.path.join(base_dir, ".env")

    if os.path.exists(filepath):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        k = k.strip()
                        v = v.strip().strip("'").strip('"')
                        if k and not os.environ.get(k):
                            os.environ[k] = v
        except Exception:
            pass


load_env_file()


class TomTomClient:
    """
    HTTP Client managing communication with TomTom Traffic Flow and Traffic Incidents APIs.
    """

    BASE_URL = "https://api.tomtom.com"

    def __init__(
        self,
        api_key: Optional[str] = None,
        timeout_sec: float = DEFAULT_TIMEOUT_SEC,
        cache_ttl_sec: float = DEFAULT_CACHE_TTL_SEC,
        force_mock: bool = False
    ):
        self.api_key = api_key or os.environ.get(ENV_TOMTOM_KEY, "").strip()
        self.timeout_sec = timeout_sec
        self.cache_ttl_sec = cache_ttl_sec
        self.force_mock = force_mock

        # In-memory operational cache: hash -> (timestamp, data)
        self._cache: Dict[str, Tuple[float, Any]] = {}

        # Telemetry metrics
        self.total_requests = 0
        self.cached_hits = 0
        self.error_count = 0
        self.last_status_code = 200
        self.last_latency_ms = 0.0

    @property
    def is_live_configured(self) -> bool:
        """Returns True if a non-empty API key is present and mock is not forced."""
        return bool(self.api_key and not self.force_mock)

    # -------------------------------------------------------------------------
    # Cache Management (Clean cache & consequences)
    # -------------------------------------------------------------------------

    def clear_cache(self) -> int:
        """Purges all entries from the client operational cache."""
        count = len(self._cache)
        self._cache.clear()
        return count

    def evict_expired(self) -> int:
        """Evicts expired records based on TTL."""
        now = time.time()
        expired = [k for k, (ts, _) in self._cache.items() if now - ts > self.cache_ttl_sec]
        for k in expired:
            del self._cache[k]
        return len(expired)

    def _get_cached(self, cache_key: str) -> Optional[Any]:
        if cache_key in self._cache:
            ts, data = self._cache[cache_key]
            if time.time() - ts <= self.cache_ttl_sec:
                self.cached_hits += 1
                return data
            else:
                del self._cache[cache_key]
        return None

    def _set_cached(self, cache_key: str, data: Any) -> None:
        self._cache[cache_key] = (time.time(), data)

    # -------------------------------------------------------------------------
    # Transport Execution
    # -------------------------------------------------------------------------

    def get(self, endpoint_path: str, params: Optional[Dict[str, Any]] = None) -> Tuple[int, Dict[str, Any]]:
        """
        Executes an HTTP GET against TomTom API.
        Returns: (http_status_code, response_dict)
        """
        self.total_requests += 1
        params = params or {}

        # Compute cache key
        cache_str = f"{endpoint_path}:{sorted(params.items())}"
        cache_key = hashlib.sha256(cache_str.encode("utf-8")).hexdigest()

        cached_val = self._get_cached(cache_key)
        if cached_val is not None:
            return 200, cached_val

        # Fallback to mock if not configured or forced
        if not self.is_live_configured:
            start_t = time.time()
            mock_resp = self._generate_mock_response(endpoint_path, params)
            self.last_latency_ms = (time.time() - start_t) * 1000.0
            self.last_status_code = 200
            self._set_cached(cache_key, mock_resp)
            return 200, mock_resp

        # Live HTTP Request
        query_params = dict(params)
        query_params["key"] = self.api_key
        qs = urllib.parse.urlencode(query_params)
        full_url = f"{self.BASE_URL}{endpoint_path}?{qs}"

        start_t = time.time()
        try:
            req = urllib.request.Request(
                full_url,
                headers={
                    "User-Agent": "CPS-Intelligent-Traffic-Signal-System/7.2 (B.Tech Mujjamil Hajju)",
                    "Accept": "application/json"
                }
            )
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as response:
                self.last_latency_ms = (time.time() - start_t) * 1000.0
                self.last_status_code = response.status
                body = response.read().decode("utf-8")
                parsed = json.loads(body)
                self._set_cached(cache_key, parsed)
                return response.status, parsed

        except urllib.error.HTTPError as he:
            self.last_latency_ms = (time.time() - start_t) * 1000.0
            self.last_status_code = he.code
            self.error_count += 1
            logger.warning(f"TomTom HTTP Error {he.code}: {he.reason}")
            try:
                err_body = json.loads(he.read().decode("utf-8"))
            except Exception:
                err_body = {"error": str(he.reason), "code": he.code}
            return he.code, err_body

        except urllib.error.URLError as ue:
            self.last_latency_ms = (time.time() - start_t) * 1000.0
            self.last_status_code = 503
            self.error_count += 1
            logger.warning(f"TomTom Network/URL Error: {ue.reason}")
            return 503, {"error": "Network unreachable", "detail": str(ue.reason)}

        except Exception as ex:
            self.last_latency_ms = (time.time() - start_t) * 1000.0
            self.last_status_code = 500
            self.error_count += 1
            logger.warning(f"TomTom Internal Exception: {ex}")
            return 500, {"error": "Internal client error", "detail": str(ex)}

    # -------------------------------------------------------------------------
    # Deterministic Mock Engine
    # -------------------------------------------------------------------------

    def _generate_mock_response(self, endpoint_path: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Produces realistic, calibrated TomTom Traffic API responses offline
        for demonstrations and testing across Indian metropolitan corridors.
        """
        now = time.time()

        # 1. Flow Segment Mock
        if "flowSegmentData" in endpoint_path:
            point_str = str(params.get("point", "18.5204,73.8567"))
            try:
                p_lat, p_lon = [float(x.strip()) for x in point_str.split(",")]
            except Exception:
                p_lat, p_lon = 18.5204, 73.8567

            # Calibrate speed based on coordinates & time
            seed = int(abs(p_lat * 1000 + p_lon * 100)) % 100
            free_flow = 50.0 + (seed % 20)  # 50 - 70 km/h
            congestion_factor = 0.45 + 0.5 * abs(math.sin((p_lat + p_lon) * 10.0))
            current_speed = max(10.0, round(free_flow * congestion_factor, 1))

            distance_m = 650.0
            free_flow_time = round(distance_m / (free_flow * (1000.0 / 3600.0)))
            current_time = round(distance_m / (current_speed * (1000.0 / 3600.0)))

            return {
                "flowSegmentData": {
                    "frc": "FRC1",
                    "currentSpeed": current_speed,
                    "freeFlowSpeed": free_flow,
                    "currentTravelTime": current_time,
                    "freeFlowTravelTime": free_flow_time,
                    "confidence": 0.88,
                    "roadClosure": False,
                    "coordinates": {
                        "coordinate": [
                            {"latitude": p_lat - 0.002, "longitude": p_lon - 0.002},
                            {"latitude": p_lat + 0.002, "longitude": p_lon + 0.002}
                        ]
                    }
                }
            }

        # 2. Incident Details Mock
        if "incidentDetails" in endpoint_path:
            bbox = params.get("bbox", "73.74,18.42,73.98,18.62")
            return {
                "incidents": [
                    {
                        "type": "CLUSTER",
                        "geometry": {"type": "Point", "coordinates": [73.8296, 18.5385]},
                        "properties": {
                            "id": "mock_inc_01",
                            "iconCategory": 6,  # Jam
                            "magnitudeOfDelay": 2,  # Moderate
                            "delay": 240,  # 4 minutes delay
                            "length": 450,
                            "events": [
                                {"code": 101, "description": "Stationary traffic / Congestion"}
                            ],
                            "roadNumbers": ["Ganeshkhind Road"]
                        }
                    },
                    {
                        "type": "CLUSTER",
                        "geometry": {"type": "Point", "coordinates": [73.8584, 18.5015]},
                        "properties": {
                            "id": "mock_inc_02",
                            "iconCategory": 9,  # Road Works
                            "magnitudeOfDelay": 1,  # Minor
                            "delay": 90,
                            "length": 200,
                            "events": [
                                {"code": 500, "description": "Road maintenance work"}
                            ],
                            "roadNumbers": ["Swargate Chowk"]
                        }
                    }
                ]
            }

        # Default fallback
        return {"status": "OK", "source": "tomtom_offline_mock", "timestamp": now}
