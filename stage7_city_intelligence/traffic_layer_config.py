"""
stage7_city_intelligence/traffic_layer_config.py
-------------------------------------------------
Configuration & Serialization for Google Maps JavaScript API and TrafficLayer.

Provides:
  1. Default zoom, center coordinates, and map styling for intersection analysis.
  2. TrafficLayer configuration presets.
  3. Pre-configured city views for quick navigation in the Web Command Center.
"""

from typing import Dict, Any, List

DEFAULT_MAP_STYLES = [
    {
        "featureType": "all",
        "elementType": "labels.text.fill",
        "stylers": [{"color": "#cbd5e1"}]
    },
    {
        "featureType": "all",
        "elementType": "labels.text.stroke",
        "stylers": [{"color": "#0f172a"}, {"weight": 2}]
    },
    {
        "featureType": "administrative",
        "elementType": "geometry",
        "stylers": [{"color": "#334155"}]
    },
    {
        "featureType": "landscape",
        "elementType": "geometry",
        "stylers": [{"color": "#0b0f19"}]
    },
    {
        "featureType": "road",
        "elementType": "geometry",
        "stylers": [{"color": "#1e293b"}]
    },
    {
        "featureType": "water",
        "elementType": "geometry",
        "stylers": [{"color": "#0284c7"}]
    }
]


class TrafficLayerConfig:
    """
    Supplies configuration parameters for Google Maps TrafficLayer rendering.
    """

    @staticmethod
    def get_map_options(
        center_lat: float = 18.5398,
        center_lng: float = 73.8322,
        zoom: int = 16
    ) -> Dict[str, Any]:
        """Generate options object for initializing google.maps.Map."""
        return {
            "center": {"lat": center_lat, "lng": center_lng},
            "zoom": max(10, min(20, zoom)),
            "mapTypeId": "roadmap",
            "disableDefaultUI": False,
            "zoomControl": True,
            "mapTypeControl": False,
            "streetViewControl": False,
            "fullscreenControl": True,
            "styles": DEFAULT_MAP_STYLES
        }

    @staticmethod
    def get_traffic_layer_options(auto_refresh: bool = True) -> Dict[str, Any]:
        """Parameters for initializing google.maps.TrafficLayer."""
        return {
            "autoRefresh": auto_refresh,
            "trafficModel": "best_guess"
        }
