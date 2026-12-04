"""
stage7_city_intelligence/india_traffic_service.py
-------------------------------------------------
High-Level India Traffic Intelligence Visualization Service.

Orchestrates multi-city geospatial data, live provider feeds,
CPS signal states, and Stage 8 AI predictions into unified API endpoints.
"""

import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

from .india_map_config import (
    INDIA_CENTER,
    INDIA_BOUNDING_BOX,
    ZOOM_THRESHOLDS,
    TRAFFIC_MODES,
    NATIONAL_HIGHWAYS,
    PROVIDERS
)
from .city_registry import CityRegistry, get_city_registry
from .traffic_database import TrafficDatabase, get_traffic_database
from .map_data_adapter import MapDataAdapter

logger = logging.getLogger("IndiaTrafficService")


class IndiaTrafficService:
    """
    Core backend service powering the Interactive India-Wide Traffic Map.
    """

    def __init__(
        self,
        registry: Optional[CityRegistry] = None,
        database: Optional[TrafficDatabase] = None
    ):
        self.registry = registry or get_city_registry()
        self.database = database or get_traffic_database()
        self.adapter = MapDataAdapter()

    def get_map_config(self) -> Dict[str, Any]:
        """Returns baseline configuration for the India interactive map."""
        return {
            "center": INDIA_CENTER,
            "bounding_box": INDIA_BOUNDING_BOX,
            "zoom_thresholds": ZOOM_THRESHOLDS,
            "modes": TRAFFIC_MODES,
            "providers": PROVIDERS,
            "total_registered_cities": len(self.registry.get_city_ids()),
            "status": "OPERATIONAL"
        }

    def get_cities_summary(self) -> List[Dict[str, Any]]:
        """Returns national overview of all registered Indian cities."""
        summaries = []
        for city_id in self.registry.get_city_ids():
            city = self.registry.get_city(city_id)
            if not city:
                continue

            # Check if city has live or recent observations in database
            recent_obs = []
            try:
                recent_obs = self.database.get_recent_observations(city_id, limit=5)
            except Exception as e:
                logger.debug(f"Could not retrieve observations for {city_id}: {e}")

            intersections = city.get("intersections", [])
            segments = city.get("road_segments", [])

            summaries.append({
                "city_id": city_id,
                "name": city.get("name"),
                "state": city.get("state"),
                "country": city.get("country", "India"),
                "center": city.get("center_coordinates"),
                "bounding_box": city.get("bounding_box"),
                "intersection_count": len(intersections),
                "road_segment_count": len(segments),
                "enabled_providers": city.get("enabled_providers", []),
                "has_recent_data": len(recent_obs) > 0,
                "recent_observations_count": len(recent_obs)
            })
        return summaries

    def get_highways_geojson(self) -> Dict[str, Any]:
        """Returns GeoJSON FeatureCollection of Indian National Highways & Expressways."""
        return self.adapter.highways_to_geojson(NATIONAL_HIGHWAYS)

    def get_intersections_geojson(self, city_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Returns GeoJSON FeatureCollection of monitored intersections.
        Filters by city_id if specified; otherwise returns national intersections.
        """
        features = []
        city_ids = [city_id] if city_id else self.registry.get_city_ids()

        for cid in city_ids:
            city = self.registry.get_city(cid)
            if not city:
                continue

            for inter in city.get("intersections", []):
                inter_id = inter.get("intersection_id")

                # Try to fetch latest live observation from DB
                live_obs = None
                try:
                    obs_list = self.database.get_recent_observations(cid, limit=20)
                    for o in obs_list:
                        if o.get("intersection_id") == inter_id or o.get("road_segment_id") == inter_id:
                            live_obs = o
                            break
                except Exception:
                    pass

                # Build GeoJSON feature
                feat = self.adapter.normalize_intersection_telemetry(
                    intersection=inter,
                    city_id=cid,
                    live_obs=live_obs,
                    cps_state=None
                )
                features.append(feat)

        return self.adapter.format_feature_collection(features)

    def get_intersection_detail(self, intersection_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves detailed drawer information for a single intersection.
        Strictly enforces: never return 0 for unmeasured metrics.
        """
        target_intersection = None
        target_city_id = None

        for cid in self.registry.get_city_ids():
            city = self.registry.get_city(cid)
            if not city:
                continue
            for inter in city.get("intersections", []):
                if inter.get("intersection_id") == intersection_id:
                    target_intersection = inter
                    target_city_id = cid
                    break
            if target_intersection:
                break

        if not target_intersection:
            return None

        # Query recent observations from database
        recent_obs = None
        try:
            obs_list = self.database.get_recent_observations(target_city_id, limit=25)
            for o in obs_list:
                if o.get("intersection_id") == intersection_id:
                    recent_obs = o
                    break
        except Exception:
            pass

        has_sensor_data = recent_obs is not None

        return {
            "intersection_id": target_intersection.get("intersection_id"),
            "name": target_intersection.get("name"),
            "city_id": target_city_id,
            "latitude": target_intersection.get("lat"),
            "longitude": target_intersection.get("lon"),
            "approaches": target_intersection.get("approaches", []),
            "has_sensor_data": has_sensor_data,
            "data_source": recent_obs.get("provider", "No active provider") if recent_obs else "N/A",
            "last_updated": recent_obs.get("timestamp", "Never") if recent_obs else "N/A",
            "traffic_volume": recent_obs.get("vehicle_count") if recent_obs and "vehicle_count" in recent_obs else "N/A",
            "current_speed_kmh": recent_obs.get("current_speed_kmh") if recent_obs and "current_speed_kmh" in recent_obs else "N/A",
            "free_flow_speed_kmh": recent_obs.get("free_flow_speed_kmh") if recent_obs and "free_flow_speed_kmh" in recent_obs else "N/A",
            "queue_length_m": recent_obs.get("queue_length_m") if recent_obs and "queue_length_m" in recent_obs else "N/A",
            "congestion_level": recent_obs.get("congestion_level", "UNKNOWN") if recent_obs else "UNKNOWN",
            "active_incidents": [],
            "signal_controller_status": "CPS_ACTIVE" if has_sensor_data else "OFFLINE_STANDBY"
        }

    def get_congestion_heatmap(self, city_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Computes congestion heatmap points based on verified historical or live database observations.
        Does not fabricate random points for cities without data.
        """
        points = []
        city_ids = [city_id] if city_id else self.registry.get_city_ids()

        for cid in city_ids:
            city = self.registry.get_city(cid)
            if not city:
                continue

            try:
                obs_list = self.database.get_recent_observations(cid, limit=50)
                for obs in obs_list:
                    # Calculate congestion weight
                    cur_speed = obs.get("current_speed_kmh")
                    ff_speed = obs.get("free_flow_speed_kmh")
                    if cur_speed is not None and ff_speed is not None and ff_speed > 0:
                        weight = max(0.0, min(1.0, 1.0 - (cur_speed / ff_speed)))
                    else:
                        c_level = obs.get("congestion_level", "LOW")
                        weight_map = {"LOW": 0.2, "MODERATE": 0.5, "HIGH": 0.8, "CRITICAL": 1.0}
                        weight = weight_map.get(c_level, 0.3)

                    lat = obs.get("latitude")
                    lon = obs.get("longitude")
                    if lat and lon:
                        points.append({
                            "lat": lat,
                            "lon": lon,
                            "name": obs.get("road_segment_name", "Segment"),
                            "city_id": cid,
                            "weight": weight,
                            "congestion_level": obs.get("congestion_level", "MODERATE"),
                            "provider": obs.get("provider", "database")
                        })
            except Exception as e:
                logger.debug(f"Heatmap extraction error for {cid}: {e}")

        # If database has no observations for the city, return empty collection (NO FABRICATION)
        return self.adapter.normalize_heatmap_points(points)

    def get_incidents_geojson(self, city_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Returns GeoJSON FeatureCollection of verified traffic incidents.
        """
        features = []
        # Query incidents recorded in database or services
        try:
            city_ids = [city_id] if city_id else self.registry.get_city_ids()
            for cid in city_ids:
                # Query database if incidents table is present
                if hasattr(self.database, "get_recent_incidents"):
                    db_incidents = self.database.get_recent_incidents(cid)
                    for inc in db_incidents:
                        feat = self.adapter.normalize_incident_to_geojson(inc, provider="tomtom")
                        if feat:
                            features.append(feat)
        except Exception as e:
            logger.debug(f"Incident retrieval exception: {e}")

        return self.adapter.format_feature_collection(features)

    def get_ai_predictions_geojson(
        self,
        city_id: Optional[str] = None,
        horizon_minutes: int = 30
    ) -> Dict[str, Any]:
        """
        Integrates Stage 8 AI Traffic Prediction Engine to generate GeoJSON forecast layer.
        """
        features = []
        target_cities = [city_id] if city_id else self.registry.get_city_ids()

        try:
            from stage8_traffic_prediction import get_traffic_prediction_engine
            engine = get_traffic_prediction_engine()

            for cid in target_cities:
                city = self.registry.get_city(cid)
                if not city:
                    continue

                try:
                    forecast = engine.predict_city_traffic(cid, horizon_minutes=horizon_minutes)
                    if forecast and "predictions" in forecast:
                        for pred in forecast["predictions"]:
                            pred["city_id"] = cid
                            pred["horizon_minutes"] = horizon_minutes
                            feat = self.adapter.normalize_prediction_to_geojson(pred)
                            features.append(feat)
                    elif forecast and "predicted_volume" in forecast:
                        # City-level forecast mapped to intersections
                        for inter in city.get("intersections", []):
                            pred_copy = dict(forecast)
                            pred_copy["city_id"] = cid
                            pred_copy["intersection_id"] = inter.get("intersection_id")
                            pred_copy["lat"] = inter.get("lat")
                            pred_copy["lon"] = inter.get("lon")
                            pred_copy["horizon_minutes"] = horizon_minutes
                            feat = self.adapter.normalize_prediction_to_geojson(pred_copy)
                            features.append(feat)
                except Exception as e:
                    logger.debug(f"Stage 8 prediction error for {cid}: {e}")
        except ImportError:
            logger.warning("Stage 8 TrafficPredictionEngine not available for AI prediction layer.")

        return self.adapter.format_feature_collection(features)


_service_instance: Optional[IndiaTrafficService] = None


def get_india_traffic_service() -> IndiaTrafficService:
    """Singleton getter for IndiaTrafficService."""
    global _service_instance
    if _service_instance is None:
        _service_instance = IndiaTrafficService()
    return _service_instance
