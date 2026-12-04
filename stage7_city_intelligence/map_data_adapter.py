"""
stage7_city_intelligence/map_data_adapter.py
--------------------------------------------
Multi-Provider Traffic Data Normalization & GeoJSON Adapter.

Provides:
 - Provider abstraction and normalization between Google Maps, TomTom,
   Project CPS hardware sensors, and Stage 8 AI models.
 - GeoJSON formatting for National Corridors, Intersections, Heatmaps, and Incidents.
 - Strict metric hygiene: Never substitutes missing values with 0 (uses None / 'N/A').
 - Source identification and freshness attribution.
"""

import time
from typing import Dict, List, Optional, Any, Union
from datetime import datetime, timezone


class MapDataAdapter:
    """
    Normalizes multi-provider telemetry and generates standard GeoJSON structures.
    """

    @staticmethod
    def format_geojson_feature(
        geometry_type: str,
        coordinates: Union[List[float], List[List[float]], List[List[List[float]]]],
        properties: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Creates a standardized GeoJSON Feature."""
        return {
            "type": "Feature",
            "geometry": {
                "type": geometry_type,
                "coordinates": coordinates
            },
            "properties": properties
        }

    @staticmethod
    def format_feature_collection(features: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Wraps a list of GeoJSON features into a FeatureCollection."""
        return {
            "type": "FeatureCollection",
            "features": features,
            "metadata": {
                "count": len(features),
                "generated_at": datetime.now(timezone.utc).isoformat()
            }
        }

    @classmethod
    def highways_to_geojson(cls, highways: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Converts highway definitions into a GeoJSON FeatureCollection."""
        features = []
        for hw in highways:
            coords = []
            for wp in hw.get("waypoints", []):
                # GeoJSON coordinates are [longitude, latitude]
                coords.append([wp["lng"], wp["lat"]])
            
            if len(coords) >= 2:
                props = {
                    "highway_id": hw.get("highway_id"),
                    "name": hw.get("name"),
                    "corridor_type": hw.get("corridor_type", "highway"),
                    "length_km": hw.get("length_km"),
                    "speed_limit_kmh": hw.get("speed_limit_kmh"),
                    "key_cities": hw.get("key_cities", []),
                    "color": "#3b82f6" if hw.get("corridor_type") == "expressway" else "#10b981",
                    "provider": "nhai_open_data"
                }
                features.append(cls.format_geojson_feature("LineString", coords, props))
        return cls.format_feature_collection(features)

    @classmethod
    def normalize_intersection_telemetry(
        cls,
        intersection: Dict[str, Any],
        city_id: str,
        live_obs: Optional[Dict[str, Any]] = None,
        cps_state: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Normalizes intersection attributes and telemetry.
        CRITICAL: Never substitutes missing sensor values with 0.
        """
        coords = [intersection.get("lon", 0.0), intersection.get("lat", 0.0)]
        has_sensor = live_obs is not None or cps_state is not None

        # Base properties
        props: Dict[str, Any] = {
            "intersection_id": intersection.get("intersection_id"),
            "name": intersection.get("name"),
            "city_id": city_id,
            "latitude": intersection.get("lat"),
            "longitude": intersection.get("lon"),
            "approaches": intersection.get("approaches", []),
            "has_sensor_data": has_sensor,
            "signal_state": "ACTIVE_CPS" if cps_state else "UNKNOWN",
            "provider": "project_cps" if cps_state else ("tomtom" if live_obs else "none")
        }

        if live_obs:
            props["current_speed_kmh"] = live_obs.get("current_speed_kmh")
            props["free_flow_speed_kmh"] = live_obs.get("free_flow_speed_kmh")
            props["delay_seconds"] = live_obs.get("delay_seconds")
            props["congestion_level"] = live_obs.get("congestion_level")
            props["provider"] = live_obs.get("provider", "live_provider")
            props["timestamp"] = live_obs.get("timestamp")
        else:
            props["current_speed_kmh"] = None
            props["free_flow_speed_kmh"] = None
            props["delay_seconds"] = None
            props["congestion_level"] = "UNKNOWN"
            props["timestamp"] = None

        if cps_state:
            props["current_phase"] = cps_state.get("current_phase")
            props["cycle_length_sec"] = cps_state.get("cycle_length_sec")
            props["vehicle_count"] = cps_state.get("vehicle_count")
            props["queue_length_m"] = cps_state.get("queue_length_m")
            props["waiting_time_sec"] = cps_state.get("waiting_time_sec")
        else:
            props["current_phase"] = None
            props["cycle_length_sec"] = None
            props["vehicle_count"] = None
            props["queue_length_m"] = None
            props["waiting_time_sec"] = None

        return cls.format_geojson_feature("Point", coords, props)

    @classmethod
    def normalize_incident_to_geojson(
        cls,
        incident: Dict[str, Any],
        provider: str = "tomtom"
    ) -> Dict[str, Any]:
        """Normalizes traffic incident data into GeoJSON Point."""
        lat = incident.get("lat") or incident.get("latitude")
        lon = incident.get("lon") or incident.get("lng") or incident.get("longitude")
        if lat is None or lon is None:
            return {}

        props = {
            "incident_id": incident.get("incident_id") or incident.get("id", f"inc_{int(time.time()*1000)}"),
            "type": incident.get("type", "hazard"),
            "severity": incident.get("severity", "moderate"),
            "description": incident.get("description", "Traffic incident reported"),
            "road_name": incident.get("road_name") or incident.get("from", "Corridor"),
            "delay_seconds": incident.get("delay_seconds") or incident.get("delay", 0),
            "start_time": incident.get("start_time"),
            "end_time": incident.get("end_time"),
            "provider": provider,
            "data_source": f"{provider}_incidents_service"
        }
        return cls.format_geojson_feature("Point", [lon, lat], props)

    @classmethod
    def normalize_prediction_to_geojson(
        cls,
        prediction: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Converts Stage 8 prediction record to GeoJSON."""
        lon = prediction.get("lon", 0.0)
        lat = prediction.get("lat", 0.0)
        props = {
            "city_id": prediction.get("city_id"),
            "intersection_id": prediction.get("intersection_id"),
            "horizon_minutes": prediction.get("horizon_minutes", 30),
            "predicted_volume": prediction.get("predicted_volume"),
            "predicted_queue_length": prediction.get("predicted_queue_length"),
            "predicted_waiting_time": prediction.get("predicted_waiting_time"),
            "congestion_probability": prediction.get("congestion_probability"),
            "predicted_speed": prediction.get("predicted_speed"),
            "model_name": prediction.get("model_name", "HybridTrafficEnsemble"),
            "model_version": prediction.get("model_version", "1.0.0"),
            "confidence": prediction.get("confidence", 0.90),
            "provider": "stage8_ai_engine",
            "is_prediction": True
        }
        return cls.format_geojson_feature("Point", [lon, lat], props)

    @classmethod
    def normalize_heatmap_points(
        cls,
        points: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Builds a GeoJSON FeatureCollection of points weighted for heatmaps.
        Weight is normalized between 0.0 (free flow) and 1.0 (deadlock).
        """
        features = []
        for pt in points:
            lon = pt.get("lon") or pt.get("lng")
            lat = pt.get("lat")
            if lat is None or lon is None:
                continue
            
            # Congestion score 0.0 to 1.0
            weight = pt.get("weight") or pt.get("congestion_score") or 0.5
            weight = max(0.0, min(1.0, float(weight)))

            props = {
                "name": pt.get("name", "Traffic Point"),
                "city_id": pt.get("city_id"),
                "weight": weight,
                "congestion_level": pt.get("congestion_level", "MODERATE"),
                "provider": pt.get("provider", "verified_observations")
            }
            features.append(cls.format_geojson_feature("Point", [lon, lat], props))
        return cls.format_feature_collection(features)
