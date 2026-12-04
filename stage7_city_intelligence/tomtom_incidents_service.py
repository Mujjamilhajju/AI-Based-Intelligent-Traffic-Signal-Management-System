"""
stage7_city_intelligence/tomtom_incidents_service.py
----------------------------------------------------
Service for querying and parsing TomTom Traffic Incidents details.

Provides:
  - Bounding-box incident retrieval (accidents, jams, road closures, roadworks)
  - Normalized categorization and delay severity quantification
  - Coordinates, affected roads, and impacted queue lengths
"""

import logging
from typing import Dict, List, Optional, Any
from .tomtom_client import TomTomClient

logger = logging.getLogger("TomTomIncidentsService")

CATEGORY_MAP = {
    1: "ACCIDENT",
    2: "HAZARD",
    3: "HAZARD",
    4: "WEATHER",
    5: "WEATHER",
    6: "JAM",
    7: "LANE_CLOSED",
    8: "ROAD_CLOSED",
    9: "ROAD_WORKS",
    10: "WEATHER",
    11: "FLOODING",
    14: "BROKEN_DOWN_VEHICLE"
}

MAGNITUDE_MAP = {
    0: "UNKNOWN",
    1: "MINOR",
    2: "MODERATE",
    3: "MAJOR",
    4: "UNDEFINED"
}


class TomTomIncidentsService:
    """
    Retrieves and standardizes traffic incidents using TomTom Incidents API.
    """

    INCIDENTS_BASE_ENDPOINT = "/traffic/services/5/incidentDetails/s3"

    def __init__(self, client: Optional[TomTomClient] = None):
        self.client = client or TomTomClient()

    def get_incidents_in_bbox(
        self,
        min_lat: float,
        min_lon: float,
        max_lat: float,
        max_lon: float,
        zoom: int = 10
    ) -> Dict[str, Any]:
        """
        Retrieves real-time incidents within the specified bounding box.
        TomTom s3 path format: /{min_lon},{min_lat},{max_lon},{max_lat}/{zoom}/-1/json
        """
        bbox_str = f"{min_lon:.4f},{min_lat:.4f},{max_lon:.4f},{max_lat:.4f}"
        endpoint = f"{self.INCIDENTS_BASE_ENDPOINT}/{bbox_str}/{zoom}/-1/json"

        status_code, resp = self.client.get(endpoint, {"bbox": bbox_str})

        if status_code != 200 or "incidents" not in resp:
            logger.warning(f"Failed incidents query for bbox {bbox_str} - status {status_code}")
            return {
                "success": False,
                "status_code": status_code,
                "incidents": [],
                "count": 0,
                "bbox": {"min_lat": min_lat, "min_lon": min_lon, "max_lat": max_lat, "max_lon": max_lon}
            }

        parsed_incidents = []
        raw_list = resp.get("incidents", [])

        for item in raw_list:
            props = item.get("properties", {})
            geom = item.get("geometry", {})

            # Coordinates: TomTom GeoJSON gives [lon, lat]
            coords = geom.get("coordinates", [min_lon, min_lat])
            if isinstance(coords, list) and len(coords) >= 2:
                inc_lon, inc_lat = float(coords[0]), float(coords[1])
            else:
                inc_lat, inc_lon = min_lat, min_lon

            icon_cat = int(props.get("iconCategory", 0))
            category_name = CATEGORY_MAP.get(icon_cat, "OTHER")

            mag_code = int(props.get("magnitudeOfDelay", 0))
            severity = MAGNITUDE_MAP.get(mag_code, "UNKNOWN")

            events = props.get("events", [])
            desc = events[0].get("description", "Traffic Incident") if events else "Traffic Incident"

            road_names = props.get("roadNumbers", [])
            road_name = road_names[0] if road_names else "Undisclosed Road"

            parsed_incidents.append({
                "incident_id": props.get("id", f"inc_{len(parsed_incidents)+1}"),
                "category": category_name,
                "severity": severity,
                "description": desc,
                "delay_seconds": int(props.get("delay", 0)),
                "length_meters": int(props.get("length", 0)),
                "road_name": road_name,
                "latitude": inc_lat,
                "longitude": inc_lon,
                "from_loc": props.get("from", ""),
                "to_loc": props.get("to", "")
            })

        return {
            "success": True,
            "status_code": 200,
            "count": len(parsed_incidents),
            "incidents": parsed_incidents,
            "bbox": {"min_lat": min_lat, "min_lon": min_lon, "max_lat": max_lat, "max_lon": max_lon}
        }

    def get_incidents_for_city(self, city_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Retrieves active incidents within a registered city's bounding box.
        """
        bbox = city_config.get("bounding_box", {})
        min_lat = float(bbox.get("min_lat", 0.0))
        min_lon = float(bbox.get("min_lon", 0.0))
        max_lat = float(bbox.get("max_lat", 0.0))
        max_lon = float(bbox.get("max_lon", 0.0))

        res = self.get_incidents_in_bbox(min_lat, min_lon, max_lat, max_lon)
        res["city_id"] = city_config.get("city_id", "unknown")
        res["city_name"] = city_config.get("name", "Unknown City")
        return res
