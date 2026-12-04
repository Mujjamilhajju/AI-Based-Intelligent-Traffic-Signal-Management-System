"""
stage7_city_intelligence/approach_analyzer.py
----------------------------------------------
Multi-Approach Corridor Analyzer for Real-World City Intersections.

Evaluates:
  1. Directional travel time (Traffic Duration vs Static Duration).
  2. Delay seconds & traffic delay percentage per approach.
  3. Congestion classification (LOW, MODERATE, HIGH, CRITICAL).
  4. Speed profile degradation (NORMAL, SLOW, TRAFFIC_JAM).
"""

import time
from typing import Dict, List, Optional, Any

from stage7_city_intelligence.routes_traffic_client import RoutesTrafficClient, get_routes_traffic_client
from stage7_city_intelligence.traffic_delay_calculator import TrafficDelayCalculator
from stage7_city_intelligence.congestion_analyzer import CongestionAnalyzer
from stage7_city_intelligence.intersection_manager import CityIntersection, IntersectionApproach


class ApproachAnalyzer:
    """
    Evaluates real-time traffic conditions across all approaches of an intersection.
    """

    def __init__(
        self,
        routes_client: Optional[RoutesTrafficClient] = None,
        congestion_analyzer: Optional[CongestionAnalyzer] = None,
        maps_client: Optional[Any] = None
    ):
        if routes_client:
            self.routes_client = routes_client
        elif maps_client:
            self.routes_client = RoutesTrafficClient(client=maps_client)
        else:
            self.routes_client = get_routes_traffic_client()

        self.congestion_analyzer = congestion_analyzer or CongestionAnalyzer()

    def analyze_intersection(
        self,
        intersection: CityIntersection,
        simulated_delays: Optional[Dict[str, float]] = None
    ) -> Dict[str, Any]:
        """
        Analyze all configured approaches of an intersection.
        Returns detailed directional analytics and overall intersection delay profile.
        """
        t_now = time.time()
        approach_reports: List[Dict[str, Any]] = []

        total_delay_sec = 0.0
        total_traffic_sec = 0.0
        total_static_sec = 0.0

        for app in intersection.approaches:
            sim_ratio = simulated_delays.get(app.approach_id) if simulated_delays else None
            route_res = self.routes_client.compute_approach_traffic(
                origin_lat=app.start_latitude,
                origin_lng=app.start_longitude,
                dest_lat=intersection.center_latitude,
                dest_lng=intersection.center_longitude,
                approach_id=app.approach_id,
                approach_name=app.road_name,
                corridor_name=app.road_name,
                simulated_delay_ratio=sim_ratio
            )

            delay_res = TrafficDelayCalculator.calculate_delay(
                traffic_duration_sec=route_res["traffic_duration_sec"],
                static_duration_sec=route_res["static_duration_sec"]
            )

            congestion_res = self.congestion_analyzer.analyze_approach(
                delay_info=delay_res,
                speed_intervals=route_res.get("speed_intervals", [])
            )

            total_delay_sec += delay_res["delay_seconds"]
            total_traffic_sec += delay_res["traffic_duration_sec"]
            total_static_sec += delay_res["static_duration_sec"]

            approach_reports.append({
                "approach_id": app.approach_id,
                "name": app.road_name,
                "direction_name": app.direction_name,
                "road_name": app.road_name,
                "corridor_length_m": route_res["distance_meters"],
                "distance_meters": route_res["distance_meters"],
                "static_duration_sec": delay_res["static_duration_sec"],
                "traffic_duration_sec": delay_res["traffic_duration_sec"],
                "delay_seconds": delay_res["delay_seconds"],
                "delay_percentage": delay_res["delay_percentage"],
                "congestion_category": congestion_res["congestion_category"],
                "congestion_tier": congestion_res["congestion_category"],
                "speed_intervals": route_res.get("speed_intervals", []),
                "is_simulated": route_res["is_simulated"]
            })

        # Sort approaches by delay percentage descending (Priority ranking 1, 2, 3...)
        # Break any tie by approach_id
        sorted_indices = sorted(
            range(len(approach_reports)),
            key=lambda i: (approach_reports[i]["delay_percentage"], approach_reports[i]["approach_id"]),
            reverse=True
        )
        for rank, idx in enumerate(sorted_indices, start=1):
            approach_reports[idx]["priority_rank"] = rank

        # Overall intersection metrics
        global_delay_pct = round((total_delay_sec / max(1.0, total_static_sec)) * 100.0, 2)
        global_congestion = self.congestion_analyzer.classify_delay(global_delay_pct)

        sorted_approaches = sorted(approach_reports, key=lambda x: x["priority_rank"])
        priority_order = [app["direction_name"] for app in sorted_approaches]

        return {
            "intersection_id": intersection.intersection_id,
            "intersection_name": intersection.name,
            "city": intersection.city,
            "center_coordinates": {
                "latitude": intersection.center_latitude,
                "longitude": intersection.center_longitude
            },
            "timestamp": t_now,
            "total_approaches_analyzed": len(approach_reports),
            "global_delay_percentage": global_delay_pct,
            "global_congestion_category": global_congestion,
            "highest_congested_direction": priority_order[0] if priority_order else "None",
            "direction_priority_ranking": priority_order,
            "approaches": approach_reports
        }


# Global singleton
_GLOBAL_APPROACH_ANALYZER: Optional[ApproachAnalyzer] = None

def get_approach_analyzer() -> ApproachAnalyzer:
    global _GLOBAL_APPROACH_ANALYZER
    if _GLOBAL_APPROACH_ANALYZER is None:
        _GLOBAL_APPROACH_ANALYZER = ApproachAnalyzer()
    return _GLOBAL_APPROACH_ANALYZER
