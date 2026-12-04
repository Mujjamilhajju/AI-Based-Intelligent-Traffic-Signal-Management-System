"""
stage7_city_intelligence/india_map_config.py
--------------------------------------------
India-Wide Traffic Intelligence Configuration.

Defines:
 - National center coordinates & bounding box for India
 - Zoom thresholds for multi-level exploration (National -> Highway -> City -> Intersection)
 - National highway corridors (Golden Quadrilateral, NH-48, NH-44, Expressways)
 - Visualization mode definitions (7 core operational modes)
 - Provider attribution and metadata standards
"""

from typing import Dict, List, Any

# National Geographic Center & Bounds of India
INDIA_CENTER = {
    "lat": 20.5937,
    "lng": 78.9629,
    "default_zoom": 5,
    "min_zoom": 4,
    "max_zoom": 19
}

INDIA_BOUNDING_BOX = {
    "min_lat": 8.0883,
    "max_lat": 35.5087,
    "min_lng": 68.1766,
    "max_lng": 97.4026
}

# Zoom-Based Level of Detail (LOD) Thresholds
ZOOM_THRESHOLDS = {
    "NATIONAL": {"min": 4, "max": 6, "label": "National Overview"},
    "HIGHWAY": {"min": 7, "max": 10, "label": "Highway Corridors"},
    "CITY": {"min": 11, "max": 13, "label": "City Arterial Network"},
    "INTERSECTION": {"min": 14, "max": 20, "label": "Intersection Micro-Telemetry"}
}

# 7 Core Visualization Modes
TRAFFIC_MODES = [
    {
        "id": "NATIONAL_OVERVIEW",
        "name": "National Overview",
        "description": "Macro-level traffic health across major Indian metropolitan hubs",
        "default_zoom": 5
    },
    {
        "id": "CITY_EXPLORER",
        "name": "City Explorer",
        "description": "High-fidelity arterial exploration for registered metropolitan zones",
        "default_zoom": 12
    },
    {
        "id": "HIGHWAY_INTELLIGENCE",
        "name": "Highway Intelligence",
        "description": "Interstate corridors, expressways, and freight logistics routes",
        "default_zoom": 7
    },
    {
        "id": "INTERSECTION_INTELLIGENCE",
        "name": "Intersection Intelligence",
        "description": "Real-time CPS signal states, queue balancing, and camera telemetry",
        "default_zoom": 15
    },
    {
        "id": "CONGESTION_HEATMAP",
        "name": "Congestion Heatmap",
        "description": "Kernel density estimation of traffic delay and saturation",
        "default_zoom": 11
    },
    {
        "id": "AI_PREDICTION",
        "name": "AI Prediction (Stage 8)",
        "description": "Multi-horizon forecasted traffic flow and bottleneck projection",
        "default_zoom": 12
    },
    {
        "id": "INCIDENT_MONITORING",
        "name": "Incident Monitoring",
        "description": "Active roadwork, collisions, hazardous conditions, and closures",
        "default_zoom": 10
    }
]

# Major National Highways & Expressways
NATIONAL_HIGHWAYS: List[Dict[str, Any]] = [
    {
        "highway_id": "NH_48",
        "name": "National Highway 48 (Delhi - Mumbai - Chennai)",
        "corridor_type": "national_highway",
        "length_km": 2807,
        "speed_limit_kmh": 90,
        "key_cities": ["delhi", "jaipur", "ahmedabad", "surat", "mumbai", "pune", "bengaluru", "chennai"],
        "waypoints": [
            {"lat": 28.6139, "lng": 77.2090, "city": "Delhi"},
            {"lat": 26.9124, "lng": 75.7873, "city": "Jaipur"},
            {"lat": 23.0225, "lng": 72.5714, "city": "Ahmedabad"},
            {"lat": 21.1702, "lng": 72.8311, "city": "Surat"},
            {"lat": 19.0760, "lng": 72.8777, "city": "Mumbai"},
            {"lat": 18.5204, "lng": 73.8567, "city": "Pune"},
            {"lat": 12.9716, "lng": 77.5946, "city": "Bengaluru"},
            {"lat": 13.0827, "lng": 80.2707, "city": "Chennai"}
        ]
    },
    {
        "highway_id": "NH_44",
        "name": "National Highway 44 (North-South Corridor)",
        "corridor_type": "national_highway",
        "length_km": 3745,
        "speed_limit_kmh": 90,
        "key_cities": ["chandigarh", "delhi", "nagpur", "hyderabad", "bengaluru"],
        "waypoints": [
            {"lat": 30.7333, "lng": 76.7794, "city": "Chandigarh"},
            {"lat": 28.6139, "lng": 77.2090, "city": "Delhi"},
            {"lat": 21.1458, "lng": 79.0882, "city": "Nagpur"},
            {"lat": 17.3850, "lng": 78.4867, "city": "Hyderabad"},
            {"lat": 12.9716, "lng": 77.5946, "city": "Bengaluru"}
        ]
    },
    {
        "highway_id": "MUM_PUNE_EXP",
        "name": "Mumbai-Pune Expressway (Yashwantrao Chavan)",
        "corridor_type": "expressway",
        "length_km": 94.5,
        "speed_limit_kmh": 100,
        "key_cities": ["mumbai", "pune"],
        "waypoints": [
            {"lat": 19.0330, "lng": 73.0297, "city": "Navi Mumbai (Kalamboli)"},
            {"lat": 18.7525, "lng": 73.4072, "city": "Lonavala Khandala"},
            {"lat": 18.6517, "lng": 73.7441, "city": "Dehu Road (Pune)"}
        ]
    },
    {
        "highway_id": "DEL_MEERUT_EXP",
        "name": "Delhi-Meerut Expressway",
        "corridor_type": "expressway",
        "length_km": 96.0,
        "speed_limit_kmh": 100,
        "key_cities": ["delhi"],
        "waypoints": [
            {"lat": 28.6139, "lng": 77.2400, "city": "Delhi Nizamuddin"},
            {"lat": 28.6369, "lng": 77.3750, "city": "Ghaziabad"},
            {"lat": 28.9845, "lng": 77.7064, "city": "Meerut"}
        ]
    },
    {
        "highway_id": "BLR_MYS_EXP",
        "name": "Bengaluru-Mysuru Expressway",
        "corridor_type": "expressway",
        "length_km": 118.0,
        "speed_limit_kmh": 100,
        "key_cities": ["bengaluru"],
        "waypoints": [
            {"lat": 12.8715, "lng": 77.4650, "city": "Kengeri Bengaluru"},
            {"lat": 12.5230, "lng": 76.8980, "city": "Mandya"},
            {"lat": 12.3380, "lng": 76.6540, "city": "Mysuru Outer Ring"}
        ]
    }
]

# Supported Data Providers
PROVIDERS = [
    {
        "id": "ALL",
        "name": "All Providers (Blended)",
        "description": "Multi-modal synthesis of all verified provider feeds"
    },
    {
        "id": "GOOGLE_MAPS",
        "name": "Google Maps Platform",
        "description": "Google Routes API, Places API, and native TrafficLayer"
    },
    {
        "id": "TOMTOM",
        "name": "TomTom Traffic",
        "description": "TomTom Traffic Flow Vector and Incident cluster feeds"
    },
    {
        "id": "PROJECT_CPS",
        "name": "Project CPS Sensors & Vision",
        "description": "Induction loops, YOLOv8 CV counts, and signal state machines"
    }
]
