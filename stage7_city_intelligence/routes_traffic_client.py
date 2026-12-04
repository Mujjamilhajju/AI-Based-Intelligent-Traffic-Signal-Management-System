"""
stage7_city_intelligence/routes_traffic_client.py
--------------------------------------------------
Google Routes API Client for TRAFFIC_AWARE Route Computation.

Capabilities:
  1. Executes ComputeRoutes POST requests with routingPreference: TRAFFIC_AWARE.
  2. Extracts staticDuration (uncongested baseline) vs duration (traffic-aware travel time).
  3. Extracts speedReadingIntervals (NORMAL, SLOW, TRAFFIC_JAM).
  4. Encoded polyline ingestion for map rendering.
  5. Calibrated offline simulator for testing with zero API key dependencies.
"""

import math
import time
from typing import Dict, List, Optional, Tuple, Any

ROUTES_API_URL = "https://routes.googleapis.com/directions/v2:computeRoutes"
ROUTES_FIELD_MASK = (
    "routes.duration,routes.staticDuration,routes.distanceMeters,"
    "routes.polyline.encodedPolyline,routes.travelAdvisory.speedReadingIntervals"
)


class RoutesTrafficClient:
    """
    Client for computing traffic-aware travel times and speed intervals via Routes API.
    """

    def __init__(self, client: Optional[Any] = None):
        if client is None:
            from .google_maps_client import get_google_maps_client
            self.client = get_google_maps_client()
        else:
            self.client = client

    def _parse_duration_seconds(self, duration_str: Any) -> float:
        """Parses Google duration string e.g. '154s' or float into seconds."""
        if isinstance(duration_str, (int, float)):
            return float(duration_str)
        if isinstance(duration_str, str):
            clean = duration_str.strip().rstrip("s")
            try:
                return float(clean)
            except ValueError:
                pass
        return 0.0

    def compute_approach_traffic(
        self,
        origin_lat: Optional[float] = None,
        origin_lng: Optional[float] = None,
        dest_lat: Optional[float] = None,
        dest_lng: Optional[float] = None,
        start_lat: Optional[float] = None,
        start_lng: Optional[float] = None,
        approach_id: str = "approach",
        approach_name: Optional[str] = None,
        corridor_name: Optional[str] = None,
        simulated_delay_ratio: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Compute traffic-aware travel times along an approach road leading into an intersection.
        Accepts both (origin_lat, origin_lng) and (start_lat, start_lng).
        """
        t_now = time.time()
        o_lat = float(origin_lat if origin_lat is not None else (start_lat if start_lat is not None else 18.54))
        o_lng = float(origin_lng if origin_lng is not None else (start_lng if start_lng is not None else 73.82))
        d_lat = float(dest_lat if dest_lat is not None else 18.5529)
        d_lng = float(dest_lng if dest_lng is not None else 73.8295)

        c_name = corridor_name or approach_name or "Approach Corridor"

        # If live API key is configured and not forced mock, execute real Routes API call
        if self.client.is_server_key_configured() and not getattr(self.client, "force_mock", False):
            headers = {
                "X-Goog-Api-Key": self.client.server_key,
                "X-Goog-FieldMask": ROUTES_FIELD_MASK
            }
            payload = {
                "origin": {
                    "location": {
                        "latLng": {"latitude": o_lat, "longitude": o_lng}
                    }
                },
                "destination": {
                    "location": {
                        "latLng": {"latitude": d_lat, "longitude": d_lng}
                    }
                },
                "travelMode": "DRIVE",
                "routingPreference": "TRAFFIC_AWARE",
                "extraComputations": ["TRAFFIC_ON_POLYLINE"]
            }

            success, status, data = self.client.execute_request(
                url=ROUTES_API_URL,
                method="POST",
                headers=headers,
                json_payload=payload
            )

            if success and data.get("routes"):
                route = data["routes"][0]
                traffic_sec = self._parse_duration_seconds(route.get("duration", "0s"))
                static_sec = self._parse_duration_seconds(route.get("staticDuration", "0s"))
                distance_m = float(route.get("distanceMeters", 500))
                advisory = route.get("travelAdvisory", {})
                speed_intervals = advisory.get("speedReadingIntervals", [])
                polyline = route.get("polyline", {}).get("encodedPolyline", "")

                return {
                    "approach_id": approach_id,
                    "corridor_name": c_name,
                    "static_duration_sec": static_sec,
                    "traffic_duration_sec": traffic_sec,
                    "static_duration_s": static_sec,
                    "traffic_duration_s": traffic_sec,
                    "distance_meters": distance_m,
                    "distance_m": distance_m,
                    "speed_intervals": speed_intervals,
                    "polyline": polyline,
                    "is_simulated": False,
                    "timestamp": t_now,
                    "raw_status": "OK"
                }

        # Offline Calibrated Physics Simulation
        d_lat_diff = (d_lat - o_lat) * 111139.0
        d_lng_diff = (d_lng - o_lng) * 111139.0 * math.cos(math.radians(d_lat))
        distance_m = max(100.0, math.sqrt(d_lat_diff ** 2 + d_lng_diff ** 2))

        # Free-flow speed on urban arterial: ~45 km/h (12.5 m/s)
        free_flow_speed = 12.5
        static_duration_sec = round(distance_m / free_flow_speed, 1)

        # Dynamic congestion multiplier (or explicit override for tests)
        if simulated_delay_ratio is not None:
            delay_factor = max(0.0, simulated_delay_ratio)
        else:
            hash_val = abs(hash(f"{o_lat:.4f}_{d_lat:.4f}_{approach_id}")) % 100
            delay_factor = (hash_val / 100.0) * 0.85

        traffic_duration_sec = round(static_duration_sec * (1.0 + delay_factor), 1)

        # Speed categories breakdown
        intervals = []
        if delay_factor < 0.20:
            intervals.append({"speed": "NORMAL", "startPolylinePointIndex": 0, "endPolylinePointIndex": 50})
        elif delay_factor < 0.50:
            intervals.append({"speed": "NORMAL", "startPolylinePointIndex": 0, "endPolylinePointIndex": 25})
            intervals.append({"speed": "SLOW", "startPolylinePointIndex": 25, "endPolylinePointIndex": 50})
        else:
            intervals.append({"speed": "NORMAL", "startPolylinePointIndex": 0, "endPolylinePointIndex": 15})
            intervals.append({"speed": "SLOW", "startPolylinePointIndex": 15, "endPolylinePointIndex": 30})
            intervals.append({"speed": "TRAFFIC_JAM", "startPolylinePointIndex": 30, "endPolylinePointIndex": 50})

        return {
            "approach_id": approach_id,
            "corridor_name": c_name,
            "static_duration_sec": static_duration_sec,
            "traffic_duration_sec": traffic_duration_sec,
            "static_duration_s": static_duration_sec,
            "traffic_duration_s": traffic_duration_sec,
            "distance_meters": round(distance_m, 1),
            "distance_m": round(distance_m, 1),
            "speed_intervals": intervals,
            "polyline": "mock_encoded_polyline_geometry",
            "is_simulated": True,
            "timestamp": t_now,
            "raw_status": "MOCK_CALIBRATED"
        }


# Global singleton
_GLOBAL_ROUTES_CLIENT: Optional[RoutesTrafficClient] = None

def get_routes_traffic_client() -> RoutesTrafficClient:
    global _GLOBAL_ROUTES_CLIENT
    if _GLOBAL_ROUTES_CLIENT is None:
        _GLOBAL_ROUTES_CLIENT = RoutesTrafficClient()
    return _GLOBAL_ROUTES_CLIENT
