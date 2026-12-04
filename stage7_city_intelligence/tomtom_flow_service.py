"""
stage7_city_intelligence/tomtom_flow_service.py
-----------------------------------------------
Service for querying and analyzing TomTom Traffic Flow segment data.

Provides:
  - Segment speed (current vs free-flow in km/h)
  - Travel time & delay percentage calculations
  - Standardized congestion categorization (LOW, MODERATE, HIGH, CRITICAL)
  - Segment and corridor-level batch assessments
"""

import logging
from typing import Dict, List, Optional, Any
from .tomtom_client import TomTomClient

logger = logging.getLogger("TomTomFlowService")


class TomTomFlowService:
    """
    Retrieves and interprets road segment speeds and travel durations using TomTom Flow API.
    """

    FLOW_ENDPOINT = "/traffic/services/4/flowSegmentData/absolute/10/json"

    def __init__(self, client: Optional[TomTomClient] = None):
        self.client = client or TomTomClient()

    def get_flow_for_point(self, lat: float, lon: float, unit: str = "KMPH") -> Dict[str, Any]:
        """
        Queries TomTom Traffic Flow API for the road segment closest to (lat, lon).
        Returns a normalized dictionary of traffic flow metrics.
        """
        params = {
            "point": f"{lat:.6f},{lon:.6f}",
            "unit": unit
        }

        status_code, resp = self.client.get(self.FLOW_ENDPOINT, params)

        if status_code != 200 or "flowSegmentData" not in resp:
            logger.warning(f"Failed flow query at ({lat}, {lon}) - status {status_code}")
            return {
                "success": False,
                "status_code": status_code,
                "error": resp.get("error", "No flow data returned"),
                "point": {"lat": lat, "lon": lon}
            }

        flow = resp["flowSegmentData"]
        curr_speed = float(flow.get("currentSpeed", 0.0))
        free_flow_speed = float(flow.get("freeFlowSpeed", curr_speed or 50.0))
        curr_time = float(flow.get("currentTravelTime", 0.0))
        free_flow_time = float(flow.get("freeFlowTravelTime", curr_time or 60.0))
        confidence = float(flow.get("confidence", 0.5))
        road_closure = bool(flow.get("roadClosure", False))

        # Calculate Traffic Delay Percentage
        if free_flow_time > 0 and curr_time >= free_flow_time:
            delay_pct = round(((curr_time - free_flow_time) / free_flow_time) * 100.0, 1)
        else:
            delay_pct = 0.0

        congestion_level = self._classify_congestion(delay_pct, road_closure)

        return {
            "success": True,
            "status_code": status_code,
            "point": {"lat": lat, "lon": lon},
            "current_speed_kmh": curr_speed,
            "free_flow_speed_kmh": free_flow_speed,
            "current_travel_time_sec": curr_time,
            "free_flow_travel_time_sec": free_flow_time,
            "traffic_delay_percentage": delay_pct,
            "congestion_level": congestion_level,
            "confidence": confidence,
            "road_closure": road_closure,
            "frc": flow.get("frc", "FRC1"),
            "coordinates": flow.get("coordinates", {}).get("coordinate", [])
        }

    def get_flow_for_segment(self, segment: Dict[str, Any]) -> Dict[str, Any]:
        """
        Queries flow at the mid-point of a configured road segment.
        """
        coords = segment.get("coordinates", {})
        start = coords.get("start", {})
        end = coords.get("end", {})

        s_lat = start.get("lat", 0.0)
        s_lon = start.get("lon", 0.0)
        e_lat = end.get("lat", s_lat)
        e_lon = end.get("lon", s_lon)

        mid_lat = (s_lat + e_lat) / 2.0
        mid_lon = (s_lon + e_lon) / 2.0

        res = self.get_flow_for_point(mid_lat, mid_lon)
        res["segment_id"] = segment.get("segment_id", "unknown")
        res["segment_name"] = segment.get("name", "Unnamed Corridor")
        res["speed_limit_kmh"] = segment.get("speed_limit_kmh", 50)
        return res

    def get_flow_for_city_segments(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Queries flow for a list of road segments.
        """
        results = []
        for seg in segments:
            results.append(self.get_flow_for_segment(seg))
        return results

    def _classify_congestion(self, delay_pct: float, road_closure: bool) -> str:
        """Categorizes congestion level based on delay percentage."""
        if road_closure or delay_pct >= 100.0:
            return "CRITICAL"
        if delay_pct >= 50.0:
            return "HIGH"
        if delay_pct >= 25.0:
            return "MODERATE"
        return "LOW"
