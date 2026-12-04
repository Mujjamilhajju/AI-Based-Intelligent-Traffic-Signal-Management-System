"""
stage7_city_intelligence/city_registry.py
-----------------------------------------
Declarative City Registry for Multi-City Traffic Intelligence.

Loads, validates, and manages multi-city profiles (Pune, Mumbai, Bengaluru, Delhi,
and future additions) from JSON configuration files without hardcoding city logic.
"""

import os
import json
import logging
from typing import Dict, List, Optional, Any, Tuple

logger = logging.getLogger("TrafficCityRegistry")

DEFAULT_CITIES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cities")


class CityValidationError(Exception):
    """Raised when a city profile fails schema validation."""
    pass


class CityRegistry:
    """
    Manages declarative city profiles, road corridors, and monitored intersections.
    """

    def __init__(self, cities_dir: Optional[str] = None):
        self.cities_dir = cities_dir or DEFAULT_CITIES_DIR
        self._cities: Dict[str, Dict[str, Any]] = {}
        self.load_cities()

    def load_cities(self) -> int:
        """
        Discovers, validates, and registers all JSON city profile files in cities_dir.
        Returns the number of successfully loaded cities.
        """
        self._cities.clear()
        if not os.path.exists(self.cities_dir):
            try:
                os.makedirs(self.cities_dir, exist_ok=True)
            except Exception as e:
                logger.error(f"Failed to create cities directory {self.cities_dir}: {e}")
                return 0

        loaded_count = 0
        for fname in sorted(os.listdir(self.cities_dir)):
            if fname.endswith(".json") and not fname.startswith("."):
                fpath = os.path.join(self.cities_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        city_data = json.load(f)
                    self._validate_and_register(city_data, fpath)
                    loaded_count += 1
                except Exception as ex:
                    logger.warning(f"Skipping invalid city profile {fname}: {ex}")

        return loaded_count

    def reload(self) -> int:
        """Flushes existing registered cities and reloads from disk."""
        return self.load_cities()

    def _validate_and_register(self, data: Dict[str, Any], filepath: str) -> None:
        """Validates JSON schema constraints for a city profile."""
        required_keys = ["city_id", "name", "state", "country", "center_coordinates", "bounding_box"]
        for k in required_keys:
            if k not in data or data[k] is None:
                raise CityValidationError(f"Missing required key '{k}' in {filepath}")

        city_id = str(data["city_id"]).strip().lower()
        if not city_id:
            raise CityValidationError(f"Invalid empty city_id in {filepath}")

        # Validate center coordinates
        center = data["center_coordinates"]
        if not isinstance(center, dict) or "lat" not in center or "lon" not in center:
            raise CityValidationError(f"Invalid center_coordinates in {filepath}")
        lat, lon = float(center["lat"]), float(center["lon"])
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            raise CityValidationError(f"Center coordinates out of range in {filepath}")

        # Validate bounding box
        bbox = data["bounding_box"]
        bbox_keys = ["min_lat", "min_lon", "max_lat", "max_lon"]
        for bk in bbox_keys:
            if bk not in bbox:
                raise CityValidationError(f"Missing bounding_box key '{bk}' in {filepath}")
        min_lat, max_lat = float(bbox["min_lat"]), float(bbox["max_lat"])
        min_lon, max_lon = float(bbox["min_lon"]), float(bbox["max_lon"])
        if min_lat >= max_lat or min_lon >= max_lon:
            raise CityValidationError(f"Invalid bounding box boundaries (min >= max) in {filepath}")

        # Normalize optional fields
        data["city_id"] = city_id
        data["collection_interval_seconds"] = int(data.get("collection_interval_seconds", 120))
        data["road_segments"] = list(data.get("road_segments", []))
        data["intersections"] = list(data.get("intersections", []))
        data["enabled_providers"] = list(data.get("enabled_providers", ["tomtom", "google_maps"]))

        self._cities[city_id] = data

    def get_city(self, city_id: str) -> Optional[Dict[str, Any]]:
        """Retrieves a city configuration by its normalized ID."""
        if not city_id:
            return None
        return self._cities.get(city_id.strip().lower())

    def list_cities(self) -> List[Dict[str, Any]]:
        """Returns all loaded city profile dicts."""
        return list(self._cities.values())

    def get_city_ids(self) -> List[str]:
        """Returns the list of registered city IDs."""
        return list(self._cities.keys())

    def get_city_names(self) -> List[str]:
        """Returns the human-readable names of all registered cities."""
        return [c["name"] for c in self._cities.values()]

    def get_city_segments(self, city_id: str) -> List[Dict[str, Any]]:
        """Returns monitored road segments for a given city."""
        city = self.get_city(city_id)
        return city.get("road_segments", []) if city else []

    def get_city_intersections(self, city_id: str) -> List[Dict[str, Any]]:
        """Returns monitored intersections for a given city."""
        city = self.get_city(city_id)
        return city.get("intersections", []) if city else []

    def find_city_by_coordinates(self, lat: float, lon: float) -> Optional[Dict[str, Any]]:
        """
        Matches latitude and longitude against registered city bounding boxes.
        Returns the first matching city or None.
        """
        for city in self._cities.values():
            bbox = city["bounding_box"]
            if (bbox["min_lat"] <= lat <= bbox["max_lat"] and
                    bbox["min_lon"] <= lon <= bbox["max_lon"]):
                return city
        return None


# Global singleton instance
_registry_instance: Optional[CityRegistry] = None


def get_city_registry(cities_dir: Optional[str] = None) -> CityRegistry:
    """Returns or initializes the global CityRegistry singleton."""
    global _registry_instance
    if _registry_instance is None or cities_dir is not None:
        _registry_instance = CityRegistry(cities_dir=cities_dir)
    return _registry_instance
