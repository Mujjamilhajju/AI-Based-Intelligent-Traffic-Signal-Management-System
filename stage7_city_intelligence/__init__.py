"""
stage7_city_intelligence Package
---------------------------------
Real-World City Traffic Intelligence & Signal Analysis Subsystem.
Integrates Google Maps Platform (Maps JS, Places, Routes, Geocoding)
with Cyber-Physical Systems (CPS) signal control algorithms.
"""

from .google_maps_client import GoogleMapsClient, get_google_maps_client
from .places_search import PlacesSearchService, get_places_service
from .geocoding_service import GeocodingService, get_geocoding_service
from .routes_traffic_client import RoutesTrafficClient, get_routes_traffic_client
from .traffic_delay_calculator import calculate_traffic_delay_percentage
from .congestion_analyzer import CongestionAnalyzer, classify_congestion, TIER_LOW, TIER_MODERATE, TIER_HIGH, TIER_CRITICAL
from .intersection_manager import IntersectionManager, CityIntersection, IntersectionApproach, get_intersection_manager
from .approach_analyzer import ApproachAnalyzer, get_approach_analyzer
from .signal_state_provider import (
    BaseSignalStateProvider,
    UnavailableSignalProvider,
    MunicipalApiSignalProvider,
    get_signal_state_provider
)
from .traffic_intelligence import TrafficIntelligenceEngine
from .city_data_validator import CityDataValidator, CityDataValidationError
from .tomtom_client import TomTomClient
from .tomtom_flow_service import TomTomFlowService
from .tomtom_incidents_service import TomTomIncidentsService
from .city_registry import CityRegistry, get_city_registry
from .traffic_database import TrafficDatabase, get_traffic_database
from .multi_city_manager import MultiCityManager, get_multi_city_manager
from .daily_analytics_engine import DailyAnalyticsEngine
from .map_data_adapter import MapDataAdapter
from .india_traffic_service import IndiaTrafficService, get_india_traffic_service
from .india_map_config import (
    INDIA_CENTER,
    INDIA_BOUNDING_BOX,
    ZOOM_THRESHOLDS,
    TRAFFIC_MODES,
    NATIONAL_HIGHWAYS,
    PROVIDERS
)

__version__ = "7.3.0"
__author__ = "Mujjamil Hajju"

__all__ = [
    "GoogleMapsClient",
    "get_google_maps_client",
    "TomTomClient",
    "TomTomFlowService",
    "TomTomIncidentsService",
    "CityRegistry",
    "get_city_registry",
    "TrafficDatabase",
    "get_traffic_database",
    "MultiCityManager",
    "get_multi_city_manager",
    "DailyAnalyticsEngine",
    "MapDataAdapter",
    "IndiaTrafficService",
    "get_india_traffic_service",
    "INDIA_CENTER",
    "INDIA_BOUNDING_BOX",
    "ZOOM_THRESHOLDS",
    "TRAFFIC_MODES",
    "NATIONAL_HIGHWAYS",
    "PROVIDERS",
    "PlacesSearchService",
    "get_places_service",
    "GeocodingService",
    "get_geocoding_service",
    "RoutesTrafficClient",
    "get_routes_traffic_client",
    "calculate_traffic_delay_percentage",
    "CongestionAnalyzer",
    "classify_congestion",
    "TIER_LOW",
    "TIER_MODERATE",
    "TIER_HIGH",
    "TIER_CRITICAL",
    "IntersectionManager",
    "CityIntersection",
    "IntersectionApproach",
    "get_intersection_manager",
    "ApproachAnalyzer",
    "get_approach_analyzer",
    "BaseSignalStateProvider",
    "UnavailableSignalProvider",
    "MunicipalApiSignalProvider",
    "get_signal_state_provider",
    "TrafficIntelligenceEngine",
    "CityDataValidator",
    "CityDataValidationError"
]
