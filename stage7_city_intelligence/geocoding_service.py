"""
stage7_city_intelligence/geocoding_service.py
----------------------------------------------
Forward and Reverse Geocoding Service for City & Intersection Coordinates.

Translates:
  - Street Address / City Name -> (Latitude, Longitude)
  - (Latitude, Longitude) -> Formatted Human-Readable Address
"""

import urllib.parse
from typing import Dict, Optional, Tuple, Any
from stage7_city_intelligence.google_maps_client import GoogleMapsClient, get_google_maps_client


class GeocodingService:
    """
    Geocoding Service for spatial coordinates translation.
    """

    def __init__(self, client: Optional[GoogleMapsClient] = None):
        self.client = client or get_google_maps_client()

    def geocode(self, address_query: str) -> Optional[Dict[str, Any]]:
        """
        Convert text address/city/road name to geographic coordinates.
        """
        q = (address_query or "").strip()
        if not q:
            return None

        if self.client.is_server_key_configured():
            url = (
                f"https://maps.googleapis.com/maps/api/geocode/json"
                f"?address={urllib.parse.quote(q)}"
                f"&key={self.client.server_key}"
                f"&region={self.client.region}"
            )
            success, status, data = self.client.execute_request(url)
            if success and data.get("status") == "OK" and data.get("results"):
                first = data["results"][0]
                loc = first.get("geometry", {}).get("location", {})
                return {
                    "formatted_address": first.get("formatted_address", q),
                    "latitude": loc.get("lat", 0.0),
                    "longitude": loc.get("lng", 0.0),
                    "place_id": first.get("place_id", ""),
                    "is_simulated": False
                }

        # Offline fallback coordinate table
        known_coords = {
            "pune": (18.5204, 73.8567),
            "mumbai": (19.0760, 72.8777),
            "delhi": (28.6139, 77.2090),
            "bengaluru": (12.9716, 77.5946),
            "bangalore": (12.9716, 77.5946),
            "new york": (40.7128, -74.0060),
            "tokyo": (35.6762, 139.6503)
        }

        lowered = q.lower()
        for k, (lat, lng) in known_coords.items():
            if k in lowered:
                return {
                    "formatted_address": f"{k.title()}, Regional Center",
                    "latitude": lat,
                    "longitude": lng,
                    "place_id": f"offline_{k}",
                    "is_simulated": True
                }

        # Safe fallback default (Pune University Circle)
        return {
            "formatted_address": f"{q}, Maharashtra, India",
            "latitude": 18.5398,
            "longitude": 73.8322,
            "place_id": "offline_default_pune",
            "is_simulated": True
        }

    def reverse_geocode(self, lat: float, lng: float) -> Optional[Dict[str, Any]]:
        """
        Convert (lat, lng) coordinates to formatted street address.
        """
        # Validate coordinate bounds
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lng <= 180.0):
            return None

        if self.client.is_server_key_configured():
            url = (
                f"https://maps.googleapis.com/maps/api/geocode/json"
                f"?latlng={lat},{lng}"
                f"&key={self.client.server_key}"
            )
            success, status, data = self.client.execute_request(url)
            if success and data.get("status") == "OK" and data.get("results"):
                first = data["results"][0]
                return {
                    "formatted_address": first.get("formatted_address", ""),
                    "place_id": first.get("place_id", ""),
                    "latitude": lat,
                    "longitude": lng,
                    "is_simulated": False
                }

        return {
            "formatted_address": f"Intersection Corridor at ({lat:.4f}, {lng:.4f})",
            "place_id": f"rev_{lat:.4f}_{lng:.4f}",
            "latitude": lat,
            "longitude": lng,
            "is_simulated": True
        }

# Global singleton
_GLOBAL_GEOCODING_SERVICE: Optional[GeocodingService] = None

def get_geocoding_service() -> GeocodingService:
    global _GLOBAL_GEOCODING_SERVICE
    if _GLOBAL_GEOCODING_SERVICE is None:
        _GLOBAL_GEOCODING_SERVICE = GeocodingService()
    return _GLOBAL_GEOCODING_SERVICE
