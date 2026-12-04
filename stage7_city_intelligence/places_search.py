"""
stage7_city_intelligence/places_search.py
------------------------------------------
Places API Integration for City, Road, Landmark, and Intersection Autocomplete.

Features:
  1. Live Places API (New) Query Autocomplete & Text Search.
  2. Curated Real-World Mock Registry for Offline Research, Tests, & Benchmarking.
  3. Structured extraction of Place IDs, formatted names, and geographical centroids.
"""

import urllib.parse
from typing import Dict, List, Optional, Any

# Real-world benchmark locations pre-calibrated with genuine GPS coordinates
PRESET_CITY_INTERSECTIONS: List[Dict[str, Any]] = [
    {
        "place_id": "pune_spotted_univ_circle",
        "alias_ids": ["mock_place_pune_univ", "pune_univ"],
        "name": "Pune University Circle (Savitribai Phule Chowk)",
        "city": "Pune",
        "state": "Maharashtra",
        "country": "India",
        "latitude": 18.5529,
        "longitude": 73.8295,
        "type": "intersection",
        "description": "Pune University Circle, Ganeshkhind Road, Pune, Maharashtra, India"
    },
    {
        "place_id": "pune_chandani_chowk",
        "alias_ids": ["mock_place_chandani_chowk"],
        "name": "Chandani Chowk Multi-Tier Interchange",
        "city": "Pune",
        "state": "Maharashtra",
        "country": "India",
        "latitude": 18.5089,
        "longitude": 73.7925,
        "type": "intersection",
        "description": "Chandani Chowk, Paud Road, Kothrud, Pune, Maharashtra, India"
    },
    {
        "place_id": "mumbai_haji_ali",
        "alias_ids": ["mock_place_mumbai_haji_ali"],
        "name": "Haji Ali Junction (Worli Sea Face)",
        "city": "Mumbai",
        "state": "Maharashtra",
        "country": "India",
        "latitude": 18.9774,
        "longitude": 72.8105,
        "type": "intersection",
        "description": "Haji Ali Dargah Junction, Lala Lajpatrai Marg, Mumbai, Maharashtra, India"
    },
    {
        "place_id": "bangalore_silk_board",
        "alias_ids": ["mock_place_silk_board"],
        "name": "Central Silk Board Junction (Hosur Rd)",
        "city": "Bengaluru",
        "state": "Karnataka",
        "country": "India",
        "latitude": 12.9172,
        "longitude": 77.6227,
        "type": "intersection",
        "description": "Central Silk Board Junction, Outer Ring Road, Bengaluru, Karnataka, India"
    },
    {
        "place_id": "delhi_ito_chowk",
        "alias_ids": ["mock_place_delhi_ito"],
        "name": "ITO Crossing (Vikas Marg & Bahadur Shah Zafar Marg)",
        "city": "Delhi",
        "state": "Delhi",
        "country": "India",
        "latitude": 28.6297,
        "longitude": 77.2415,
        "type": "intersection",
        "description": "ITO Intersection, Bahadur Shah Zafar Marg, New Delhi, Delhi, India"
    },
    {
        "place_id": "nyc_times_square",
        "alias_ids": ["mock_place_times_square"],
        "name": "Times Square Intersection (Broadway & 7th Ave)",
        "city": "New York",
        "state": "NY",
        "country": "USA",
        "latitude": 40.7580,
        "longitude": -73.9855,
        "type": "intersection",
        "description": "Times Square, Manhattan, New York, NY 10036, USA"
    }
]


class PlacesSearchService:
    """
    Search service handling Place Autocomplete and Place Details.
    """

    def __init__(self, client: Optional[Any] = None):
        if client is None:
            from .google_maps_client import get_google_maps_client
            self.client = get_google_maps_client()
        else:
            self.client = client

    def search_locations(self, query: str) -> List[Dict[str, Any]]:
        """
        Autocomplete search for cities, roads, and intersections.
        Falls back seamlessly to curated offline presets if no API key is active.
        """
        q = (query or "").strip().lower()
        if not q:
            return []

        # Live Google Places API Query if server key is configured and not forced mock
        if self.client.is_server_key_configured() and not getattr(self.client, "force_mock", False):
            url = (
                f"https://maps.googleapis.com/maps/api/place/autocomplete/json"
                f"?input={urllib.parse.quote(q)}"
                f"&key={self.client.server_key}"
                f"&region={self.client.region}"
                f"&language={self.client.language}"
            )
            success, status, data = self.client.execute_request(url)
            if success and data.get("status") == "OK":
                predictions = []
                for p in data.get("predictions", []):
                    struct = p.get("structured_formatting", {})
                    predictions.append({
                        "place_id": p.get("place_id"),
                        "description": p.get("description"),
                        "primary_text": struct.get("main_text", p.get("description")),
                        "secondary_text": struct.get("secondary_text", ""),
                        "is_simulated_preset": False
                    })
                return predictions

        # Offline Curated Fallback
        matches = []
        for item in PRESET_CITY_INTERSECTIONS:
            full_str = f"{item['name']} {item['city']} {item['state']} {item['description']}".lower()
            if q in full_str:
                matches.append({
                    "place_id": item["place_id"],
                    "description": item["description"],
                    "primary_text": item["name"],
                    "secondary_text": f"{item['city']}, {item['country']}",
                    "is_simulated_preset": True
                })

        return matches

    def get_place_details(self, place_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve coordinate and address metadata for a place ID.
        """
        if not place_id:
            return None

        # Check presets and aliases first
        for item in PRESET_CITY_INTERSECTIONS:
            aliases = item.get("alias_ids", [])
            if item["place_id"] == place_id or place_id in aliases:
                return {
                    "place_id": item["place_id"],
                    "name": item["name"],
                    "formatted_address": item["description"],
                    "latitude": item["latitude"],
                    "longitude": item["longitude"],
                    "lat": item["latitude"],
                    "lng": item["longitude"],
                    "city": item["city"],
                    "country": item["country"],
                    "is_simulated_preset": True
                }

        # Query live Google Places Details API if configured
        if self.client.is_server_key_configured() and not getattr(self.client, "force_mock", False):
            url = (
                f"https://maps.googleapis.com/maps/api/place/details/json"
                f"?place_id={urllib.parse.quote(place_id)}"
                f"&fields=name,formatted_address,geometry"
                f"&key={self.client.server_key}"
            )
            success, status, data = self.client.execute_request(url)
            if success and data.get("status") == "OK":
                res = data.get("result", {})
                loc = res.get("geometry", {}).get("location", {})
                lat_val = loc.get("lat", 18.5204)
                lng_val = loc.get("lng", 73.8567)
                return {
                    "place_id": place_id,
                    "name": res.get("name", "Intersection"),
                    "formatted_address": res.get("formatted_address", ""),
                    "latitude": lat_val,
                    "longitude": lng_val,
                    "lat": lat_val,
                    "lng": lng_val,
                    "city": "Unknown",
                    "country": "India",
                    "is_simulated_preset": False
                }

        return None


# Global singleton
_GLOBAL_PLACES_SERVICE: Optional[PlacesSearchService] = None

def get_places_service() -> PlacesSearchService:
    global _GLOBAL_PLACES_SERVICE
    if _GLOBAL_PLACES_SERVICE is None:
        _GLOBAL_PLACES_SERVICE = PlacesSearchService()
    return _GLOBAL_PLACES_SERVICE
