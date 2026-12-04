"""
stage7_city_intelligence/intersection_manager.py
-------------------------------------------------
City Intersection & Approach Corridor Configuration Registry.

Features:
  1. Registry of real-world multi-way intersections with arbitrary approaches (3-way T-junctions, 4-way, etc.).
  2. Approach corridor definitions (road name, start GPS, center GPS, storage capacity).
  3. Dynamic user configuration & persistence in project store.
"""

import json
import os
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


@dataclass
class IntersectionApproach:
    """Configuration for a single incoming approach corridor."""
    approach_id: str             # e.g. "north", "south", "east", "west"
    direction_name: str          # "North", "South", "East", "West"
    road_name: str               # e.g. "Ganeshkhind Road"
    start_latitude: float        # Approach upstream start point
    start_longitude: float
    corridor_length_m: float = 500.0
    lane_capacity: int = 20

    @property
    def name(self) -> str:
        return self.road_name

    @property
    def start_lat(self) -> float:
        return self.start_latitude

    @property
    def start_lng(self) -> float:
        return self.start_longitude

    def to_dict(self) -> Dict[str, Any]:
        return {
            "approach_id": self.approach_id,
            "direction_name": self.direction_name,
            "road_name": self.road_name,
            "name": self.road_name,
            "start_latitude": self.start_latitude,
            "start_longitude": self.start_longitude,
            "start_lat": self.start_latitude,
            "start_lng": self.start_longitude,
            "corridor_length_m": self.corridor_length_m,
            "lane_capacity": self.lane_capacity
        }


@dataclass
class CityIntersection:
    """Full configuration payload for a real-world city intersection."""
    intersection_id: str
    name: str
    city: str
    state: str
    country: str
    center_latitude: float
    center_longitude: float
    approaches: List[IntersectionApproach] = field(default_factory=list)

    @property
    def lat(self) -> float:
        return self.center_latitude

    @property
    def lng(self) -> float:
        return self.center_longitude

    def to_dict(self) -> Dict[str, Any]:
        return {
            "intersection_id": self.intersection_id,
            "name": self.name,
            "city": self.city,
            "state": self.state,
            "country": self.country,
            "center_latitude": self.center_latitude,
            "center_longitude": self.center_longitude,
            "lat": self.center_latitude,
            "lng": self.center_longitude,
            "approaches_count": len(self.approaches),
            "approaches": [app.to_dict() for app in self.approaches]
        }


def _create_default_approaches(center_lat: float, center_lng: float, road_names: Dict[str, str]) -> List[IntersectionApproach]:
    """Helper calculating 500m offset coordinates for 4 cardinal directions."""
    lat_offset = 0.0045
    lng_offset = 0.0045 / max(0.2, math.cos(math.radians(center_lat)))

    return [
        IntersectionApproach(
            approach_id="APP_PUNE_NORTH" if "Aundh" in road_names.get("north", "") else "north",
            direction_name="North",
            road_name=road_names.get("north", "North Arterial"),
            start_latitude=round(center_lat + lat_offset, 6),
            start_longitude=round(center_lng, 6)
        ),
        IntersectionApproach(
            approach_id="APP_PUNE_EAST" if "Ganeshkhind" in road_names.get("east", "") else "east",
            direction_name="East",
            road_name=road_names.get("east", "East Arterial"),
            start_latitude=round(center_lat, 6),
            start_longitude=round(center_lng + lng_offset, 6)
        ),
        IntersectionApproach(
            approach_id="APP_PUNE_SOUTH" if "Senapati" in road_names.get("south", "") else "south",
            direction_name="South",
            road_name=road_names.get("south", "South Arterial"),
            start_latitude=round(center_lat - lat_offset, 6),
            start_longitude=round(center_lng, 6)
        ),
        IntersectionApproach(
            approach_id="APP_PUNE_WEST" if "Baner" in road_names.get("west", "") else "west",
            direction_name="West",
            road_name=road_names.get("west", "West Arterial"),
            start_latitude=round(center_lat, 6),
            start_longitude=round(center_lng - lng_offset, 6)
        )
    ]


class IntersectionManager:
    """
    Registry and persistence engine for configured real-world intersections.
    """

    def __init__(self):
        self._registry: Dict[str, CityIntersection] = {}
        self._aliases: Dict[str, str] = {}
        self._seed_default_intersections()

    def _seed_default_intersections(self):
        """Seed registry with iconic benchmark intersections."""
        # 1. Pune University Circle (Pune, India)
        pune_univ = CityIntersection(
            intersection_id="pune_univ_circle",
            name="Pune University Circle",
            city="Pune",
            state="Maharashtra",
            country="India",
            center_latitude=18.5398,
            center_longitude=73.8322,
            approaches=_create_default_approaches(18.5398, 73.8322, {
                "north": "Aundh Road (Raj Bhavan)",
                "east": "Ganeshkhind Road (Shivajinagar)",
                "south": "Senapati Bapat Road",
                "west": "Baner Road (Pashan)"
            })
        )
        self._registry[pune_univ.intersection_id] = pune_univ
        self._aliases["INT_PUNE_UNIV"] = pune_univ.intersection_id
        self._aliases["pune_univ"] = pune_univ.intersection_id

        # 2. Haji Ali Junction (Mumbai, India)
        mumbai_haji = CityIntersection(
            intersection_id="mumbai_haji_ali",
            name="Haji Ali Junction",
            city="Mumbai",
            state="Maharashtra",
            country="India",
            center_latitude=18.9774,
            center_longitude=72.8105,
            approaches=_create_default_approaches(18.9774, 72.8105, {
                "north": "Worli Sea Face / Dr Annie Besant Rd",
                "east": "Tardeo Road / Pandit Madan Mohan Malaviya Marg",
                "south": "Pedder Road (Kemps Corner)",
                "west": "Lala Lajpatrai Marg (Mahalaxmi)"
            })
        )
        self._registry[mumbai_haji.intersection_id] = mumbai_haji
        self._aliases["INT_MUMBAI_HAJI"] = mumbai_haji.intersection_id

        # 3. Central Silk Board (Bengaluru, India)
        bengaluru_silk = CityIntersection(
            intersection_id="bengaluru_silk_board",
            name="Central Silk Board Junction",
            city="Bengaluru",
            state="Karnataka",
            country="India",
            center_latitude=12.9172,
            center_longitude=77.6227,
            approaches=_create_default_approaches(12.9172, 77.6227, {
                "north": "Hosur Road (Madivala)",
                "east": "Outer Ring Road (HSR Layout)",
                "south": "Hosur Main Road (Electronic City)",
                "west": "BTM Layout Ring Road"
            })
        )
        self._registry[bengaluru_silk.intersection_id] = bengaluru_silk
        self._aliases["INT_BENGALURU_SILK"] = bengaluru_silk.intersection_id

        # 4. Connaught Place / ITO (Delhi, India)
        delhi_cp = CityIntersection(
            intersection_id="delhi_connaught_place",
            name="Connaught Place Outer Circle / Barakhamba Rd",
            city="Delhi",
            state="Delhi",
            country="India",
            center_latitude=28.6304,
            center_longitude=77.2227,
            approaches=_create_default_approaches(28.6304, 77.2227, {
                "north": "Kasturba Gandhi Marg",
                "east": "Barakhamba Road",
                "south": "Janpath Road",
                "west": "Parliament Street"
            })
        )
        self._registry[delhi_cp.intersection_id] = delhi_cp
        self._aliases["INT_DELHI_ITO"] = delhi_cp.intersection_id

    def list_intersections(self) -> List[CityIntersection]:
        """Returns list of CityIntersection objects."""
        return list(self._registry.values())

    def list_intersections_dict(self) -> List[Dict[str, Any]]:
        """Returns summaries of all registered intersections."""
        return [inter.to_dict() for inter in self._registry.values()]

    def get_intersection(self, intersection_id: str) -> Optional[CityIntersection]:
        """Fetch intersection by unique ID or alias."""
        target_id = self._aliases.get(intersection_id, intersection_id)
        return self._registry.get(target_id)

    def register_intersection(self, data: Dict[str, Any]) -> CityIntersection:
        """Register an intersection from a validated dictionary."""
        inter_id = data["intersection_id"]
        approaches = []
        for app in data.get("approaches", []):
            approaches.append(IntersectionApproach(
                approach_id=app.get("approach_id", "APP"),
                direction_name=app.get("direction", app.get("direction_name", "Approach")),
                road_name=app.get("name", app.get("road_name", "Approach Road")),
                start_latitude=app.get("start_lat", app.get("start_latitude", 0.0)),
                start_longitude=app.get("start_lng", app.get("start_longitude", 0.0)),
                lane_capacity=app.get("lanes", 2) * 10
            ))

        inter = CityIntersection(
            intersection_id=inter_id,
            name=data["name"],
            city=data.get("city", "Unknown City"),
            state="Custom",
            country="India",
            center_latitude=data.get("lat", data.get("center_latitude", 0.0)),
            center_longitude=data.get("lng", data.get("center_longitude", 0.0)),
            approaches=approaches
        )
        self._registry[inter_id] = inter
        return inter

    def register_custom_intersection(
        self,
        name: str,
        city: str,
        center_lat: float,
        center_lng: float,
        approach_names: Optional[Dict[str, str]] = None
    ) -> CityIntersection:
        """Dynamically add user-configured intersection with calculated approach vectors."""
        clean_id = f"custom_{city.lower().replace(' ', '_')}_{name.lower().replace(' ', '_')}"
        road_names = approach_names or {
            "north": "North Approach",
            "east": "East Approach",
            "south": "South Approach",
            "west": "West Approach"
        }
        intersection = CityIntersection(
            intersection_id=clean_id,
            name=name,
            city=city,
            state="Configured",
            country="India",
            center_latitude=round(center_lat, 6),
            center_longitude=round(center_lng, 6),
            approaches=_create_default_approaches(center_lat, center_lng, road_names)
        )
        self._registry[clean_id] = intersection
        return intersection


# Global singleton
_GLOBAL_INTERSECTION_MGR: Optional[IntersectionManager] = None

def get_intersection_manager() -> IntersectionManager:
    global _GLOBAL_INTERSECTION_MGR
    if _GLOBAL_INTERSECTION_MGR is None:
        _GLOBAL_INTERSECTION_MGR = IntersectionManager()
    return _GLOBAL_INTERSECTION_MGR
