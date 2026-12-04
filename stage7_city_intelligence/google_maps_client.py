"""
stage7_city_intelligence/google_maps_client.py
-----------------------------------------------
Core HTTP Transport & Authentication Client for Google Maps Platform APIs.

Features:
  1. Secure Environment-Variable Credential Ingestion (Browser vs Server key isolation).
  2. Native Standard Library Networking (urllib.request, zero 3rd-party dependencies).
  3. Configurable Timeouts, Rate Limiting, and Status Handling (200, 401, 403, 429).
  4. Offline Mock Engine for Deterministic Automated Testing & Student Demonstrations.
"""

import os
import json
import time
import urllib.request
import urllib.parse
import urllib.error
from typing import Dict, List, Optional, Tuple, Any

# Environment Variable Keys
ENV_BROWSER_KEY = "GOOGLE_MAPS_BROWSER_API_KEY"
ENV_SERVER_KEY = "GOOGLE_MAPS_SERVER_API_KEY"
ENV_REGION = "GOOGLE_MAPS_REGION"
ENV_LANGUAGE = "GOOGLE_MAPS_LANGUAGE"
ENV_REFRESH_SEC = "CITY_TRAFFIC_REFRESH_SECONDS"

DEFAULT_REGION = "IN"
DEFAULT_LANGUAGE = "en"
DEFAULT_TIMEOUT_SEC = 5.0


def load_env_file(filepath: Optional[str] = None):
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


# Automatically load env on import
load_env_file()


class GoogleMapsClient:
    """
    HTTP Client managing communication with Google Maps Platform APIs.
    """

    def __init__(
        self,
        server_api_key: Optional[str] = None,
        browser_api_key: Optional[str] = None,
        region: str = DEFAULT_REGION,
        language: str = DEFAULT_LANGUAGE,
        timeout_sec: float = DEFAULT_TIMEOUT_SEC,
        force_mock: bool = False
    ):
        self.server_key = server_api_key or os.environ.get(ENV_SERVER_KEY, "").strip()
        self.browser_key = browser_api_key or os.environ.get(ENV_BROWSER_KEY, "").strip()
        self.region = region or os.environ.get(ENV_REGION, DEFAULT_REGION)
        self.language = language or os.environ.get(ENV_LANGUAGE, DEFAULT_LANGUAGE)
        self.timeout_sec = timeout_sec
        self.force_mock = force_mock

        # Telemetry metrics
        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.last_request_time = 0.0
        self.last_status_code = 0
        self.last_error_message = ""

    @property
    def is_mock_mode(self) -> bool:
        """Returns True if forced mock or no valid server key is configured."""
        return self.force_mock or not self.is_server_key_configured()

    def is_server_key_configured(self) -> bool:
        """Returns True if a non-empty server API key is provided."""
        return bool(self.server_key and len(self.server_key) >= 10)

    def is_browser_key_configured(self) -> bool:
        """Returns True if a non-empty browser API key is provided."""
        return bool(self.browser_key and len(self.browser_key) >= 10)

    def get_public_config(self) -> Dict[str, Any]:
        """Provides safe client-side config for dashboard (never exposes server key)."""
        return {
            "browser_api_key_configured": self.is_browser_key_configured(),
            "browser_api_key": self.browser_key if self.is_browser_key_configured() else "",
            "browser_key": self.browser_key if self.is_browser_key_configured() else "",
            "region": self.region,
            "language": self.language,
            "refresh_seconds": int(os.environ.get(ENV_REFRESH_SEC, 120))
        }

    def execute_request(
        self,
        url: str,
        method: str = "GET",
        headers: Optional[Dict[str, str]] = None,
        json_payload: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, int, Dict[str, Any]]:
        """
        Execute an HTTP request against Google Maps Platform.
        Returns: (success_bool, http_status_code, response_json_dict)
        """
        if self.force_mock:
            return True, 200, {"status": "MOCK_OK"}

        self.total_requests += 1
        self.last_request_time = time.time()

        req_headers = {
            "User-Agent": "CPS-SmartTraffic-Stage7/1.0",
            "Accept": "application/json"
        }
        if headers:
            req_headers.update(headers)

        data_bytes = None
        if json_payload is not None:
            data_bytes = json.dumps(json_payload).encode("utf-8")
            req_headers["Content-Type"] = "application/json"

        req = urllib.request.Request(url, data=data_bytes, headers=req_headers, method=method)

        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as response:
                status_code = response.getcode()
                raw_body = response.read().decode("utf-8")
                data = json.loads(raw_body)
                self.successful_requests += 1
                self.last_status_code = status_code
                self.last_error_message = ""
                return True, status_code, data
        except urllib.error.HTTPError as e:
            self.failed_requests += 1
            self.last_status_code = e.code
            err_msg = f"HTTP Error {e.code}: {e.reason}"
            try:
                err_body = e.read().decode("utf-8")
                err_json = json.loads(err_body)
                err_msg = err_json.get("error", {}).get("message", err_msg)
            except Exception:
                pass
            self.last_error_message = err_msg
            return False, e.code, {"error": err_msg, "status": e.code}
        except urllib.error.URLError as e:
            self.failed_requests += 1
            self.last_status_code = 0
            err_msg = f"Network Connection Error: {e.reason}"
            self.last_error_message = err_msg
            return False, 0, {"error": err_msg, "status": 0}
        except Exception as e:
            self.failed_requests += 1
            self.last_status_code = 500
            err_msg = f"Internal Request Exception: {str(e)}"
            self.last_error_message = err_msg
            return False, 500, {"error": err_msg, "status": 500}

    def places_autocomplete(self, query: str) -> Dict[str, Any]:
        """Convenience method for Places autocomplete (handles mock/offline automatically)."""
        from .places_search import PlacesSearchService
        svc = PlacesSearchService(self)
        results = svc.search_locations(query)
        predictions = []
        for r in results:
            predictions.append({
                "description": r.get("description", ""),
                "place_id": r.get("place_id", ""),
                "structured_formatting": {
                    "main_text": r.get("primary_text", ""),
                    "secondary_text": r.get("secondary_text", "")
                }
            })
        return {"predictions": predictions, "status": "OK"}

    def place_details(self, place_id: str) -> Dict[str, Any]:
        """Convenience method for Place Details (handles mock/offline automatically)."""
        from .places_search import PlacesSearchService
        svc = PlacesSearchService(self)
        details = svc.get_place_details(place_id)
        if not details:
            return {"status": "NOT_FOUND", "result": {}}

        lat = details.get("latitude", details.get("lat", 18.5204))
        lng = details.get("longitude", details.get("lng", 73.8567))
        return {
            "status": "OK",
            "result": {
                "name": details.get("name", "Intersection"),
                "formatted_address": details.get("formatted_address", ""),
                "geometry": {
                    "location": {"lat": lat, "lng": lng}
                }
            }
        }

    def compute_routes(
        self,
        origin_lat: float,
        origin_lng: float,
        dest_lat: float,
        dest_lng: float
    ) -> Dict[str, Any]:
        """Convenience method for Routes API computeRoutes (handles mock/offline automatically)."""
        from .routes_traffic_client import RoutesTrafficClient
        svc = RoutesTrafficClient(self)
        res = svc.compute_approach_traffic(origin_lat, origin_lng, dest_lat, dest_lng)
        return {
            "routes": [
                {
                    "duration": f"{res['traffic_duration_sec']}s",
                    "staticDuration": f"{res['static_duration_sec']}s",
                    "distanceMeters": res["distance_meters"],
                    "polyline": {"encodedPolyline": res.get("polyline", "")},
                    "travelAdvisory": {
                        "speedReadingIntervals": res.get("speed_intervals", [])
                    }
                }
            ]
        }


# Global singleton instance
_GLOBAL_MAPS_CLIENT: Optional[GoogleMapsClient] = None

def get_google_maps_client() -> GoogleMapsClient:
    global _GLOBAL_MAPS_CLIENT
    if _GLOBAL_MAPS_CLIENT is None:
        _GLOBAL_MAPS_CLIENT = GoogleMapsClient()
    return _GLOBAL_MAPS_CLIENT
