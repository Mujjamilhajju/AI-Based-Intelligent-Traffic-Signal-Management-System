"""
city_data_validator.py
Stage 7 - City and Intersection Data Validation Module

Enforces data integrity, geometric sanity, and bounds checking for:
- Geographic coordinates (latitude/longitude)
- Approach corridors and intersection geometries
- Routing duration values
- Search queries and API response payloads
"""

from typing import Dict, Any, List, Tuple, Optional
import math


class CityDataValidationError(ValueError):
    """Raised when geographic or operational data fails validation."""
    pass


class CityDataValidator:
    """
    Validates input parameters and external API responses for the
    Stage 7 City Traffic Intelligence Subsystem.
    """

    LAT_MIN = -90.0
    LAT_MAX = 90.0
    LNG_MIN = -180.0
    LNG_MAX = 180.0
    MAX_QUERY_LEN = 150
    MIN_APPROACH_DISTANCE_M = 20.0
    MAX_APPROACH_DISTANCE_M = 15000.0  # 15km corridor max

    @classmethod
    def validate_coordinates(cls, lat: float, lng: float, label: str = "coordinates") -> Tuple[float, float]:
        """
        Validates latitude and longitude within world bounds.
        """
        try:
            flat = float(lat)
            flng = float(lng)
        except (ValueError, TypeError) as e:
            raise CityDataValidationError(f"Invalid numeric format for {label}: lat={lat}, lng={lng}") from e

        if math.isnan(flat) or math.isinf(flat):
            raise CityDataValidationError(f"Latitude for {label} is NaN or Inf")
        if math.isnan(flng) or math.isinf(flng):
            raise CityDataValidationError(f"Longitude for {label} is NaN or Inf")

        if not (cls.LAT_MIN <= flat <= cls.LAT_MAX):
            raise CityDataValidationError(
                f"Latitude {flat} for {label} out of bounds [{cls.LAT_MIN}, {cls.LAT_MAX}]"
            )
        if not (cls.LNG_MIN <= flng <= cls.LNG_MAX):
            raise CityDataValidationError(
                f"Longitude {flng} for {label} out of bounds [{cls.LNG_MIN}, {cls.LNG_MAX}]"
            )

        return flat, flng

    @classmethod
    def validate_query_string(cls, query: str, field_name: str = "query") -> str:
        """
        Validates search query string length and content.
        """
        if not isinstance(query, str):
            raise CityDataValidationError(f"{field_name} must be a string, got {type(query).__name__}")
        
        cleaned = query.strip()
        if not cleaned:
            raise CityDataValidationError(f"{field_name} cannot be empty or whitespace only")

        if len(cleaned) > cls.MAX_QUERY_LEN:
            cleaned = cleaned[:cls.MAX_QUERY_LEN]

        return cleaned

    @classmethod
    def validate_travel_durations(
        cls,
        traffic_duration_s: float,
        static_duration_s: float
    ) -> Tuple[float, float]:
        """
        Validates traffic and static duration values from Routes API.
        """
        try:
            t_dur = float(traffic_duration_s)
            s_dur = float(static_duration_s)
        except (ValueError, TypeError) as e:
            raise CityDataValidationError(f"Durations must be numeric: traffic={traffic_duration_s}, static={static_duration_s}") from e

        if t_dur < 0.0 or s_dur < 0.0:
            raise CityDataValidationError(f"Durations cannot be negative: traffic={t_dur}, static={s_dur}")

        # Minimum baseline 1 second to prevent division by zero
        s_dur = max(1.0, s_dur)
        t_dur = max(0.0, t_dur)

        return t_dur, s_dur

    @classmethod
    def validate_intersection_dict(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validates an intersection dictionary representation before registration.
        """
        if not isinstance(data, dict):
            raise CityDataValidationError("Intersection data must be a dictionary")

        inter_id = data.get("intersection_id")
        if not inter_id or not isinstance(inter_id, str):
            raise CityDataValidationError("Missing or invalid intersection_id")

        name = data.get("name")
        if not name or not isinstance(name, str):
            raise CityDataValidationError("Missing or invalid intersection name")

        city = data.get("city", "Unknown City")

        lat = data.get("lat")
        lng = data.get("lng")
        if lat is None or lng is None:
            raise CityDataValidationError("Missing center latitude or longitude")
        flat, flng = cls.validate_coordinates(lat, lng, f"intersection '{name}'")

        approaches = data.get("approaches", [])
        if not isinstance(approaches, list) or len(approaches) == 0:
            raise CityDataValidationError(f"Intersection '{name}' must have at least one approach corridor")

        validated_approaches = []
        for idx, app in enumerate(approaches):
            if not isinstance(app, dict):
                raise CityDataValidationError(f"Approach #{idx} must be a dictionary")

            app_id = app.get("approach_id") or f"APP_{idx+1}"
            app_name = app.get("name") or app_id
            direction = app.get("direction", "CUSTOM")

            s_lat = app.get("start_lat")
            s_lng = app.get("start_lng")
            if s_lat is None or s_lng is None:
                raise CityDataValidationError(f"Approach '{app_name}' missing start coordinates")

            fs_lat, fs_lng = cls.validate_coordinates(s_lat, s_lng, f"approach '{app_name}' start")

            validated_approaches.append({
                "approach_id": str(app_id),
                "name": str(app_name),
                "direction": str(direction),
                "start_lat": fs_lat,
                "start_lng": fs_lng,
                "lanes": max(1, int(app.get("lanes", 2))),
                "capacity_veh_per_hr": max(100, int(app.get("capacity_veh_per_hr", 1800)))
            })

        return {
            "intersection_id": str(inter_id),
            "name": str(name),
            "city": str(city),
            "lat": flat,
            "lng": flng,
            "approaches": validated_approaches
        }
