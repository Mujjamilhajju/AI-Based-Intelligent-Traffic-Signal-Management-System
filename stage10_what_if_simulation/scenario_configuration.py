"""
stage10_what_if_simulation/scenario_configuration.py
----------------------------------------------------
Stage 10: What-If Scenario Simulator - Scenario Configurations & Presets.

Supports 10 Scenario Types:
 1. VOLUME_SURGE: Traffic volume increase (+20% to +150%) or decrease (-10% to -50%)
 2. ROAD_CLOSURE: Approach capacity set to 0, forcing complete detour
 3. ACCIDENT: Capacity reduced by 50-75%, incident delay spike
 4. AMBULANCE_PREEMPTION: Emergency vehicle arrival requiring zero-wait green corridor
 5. CAMERA_FAILURE: Vision confidence drops to 0, blacking out CV counts
 6. SENSOR_FAILURE: Induction loop freezes / disconnects
 7. COMMUNICATION_LATENCY: Telemetry lag of 200ms to 2500ms
 8. SIGNAL_MALFUNCTION: Phase stuck on flashing amber, forcing fail-safe fallback
 9. PEAK_HOUR_SPIKE: Consecutive arrival platoons exceeding nominal saturation
 10. ALTERNATIVE_TIMINGS: Evaluates Fixed-Time vs Webster Adaptive vs AI-Predictive
"""

from typing import Dict, List, Any, Optional

class ScenarioConfiguration:
    """
    Data model encapsulating scenario parameters, vehicle mix, and environmental conditions.
    """

    SCENARIO_TYPES = [
        "VOLUME_SURGE",
        "ROAD_CLOSURE",
        "ACCIDENT",
        "AMBULANCE_PREEMPTION",
        "CAMERA_FAILURE",
        "SENSOR_FAILURE",
        "COMMUNICATION_LATENCY",
        "SIGNAL_MALFUNCTION",
        "PEAK_HOUR_SPIKE",
        "ALTERNATIVE_TIMINGS"
    ]

    def __init__(
        self,
        scenario_type: str,
        name: str = "",
        city_id: str = "pune",
        intersection_id: str = "pune_univ_circle",
        duration_seconds: int = 300,
        volume_multiplier: float = 1.0,
        closed_approaches: Optional[List[str]] = None,
        accident_approach: Optional[str] = None,
        accident_severity: float = 0.60,  # 60% capacity drop
        emergency_arrival_time_sec: Optional[int] = None,
        camera_failure: bool = False,
        sensor_failure: bool = False,
        network_latency_ms: int = 0,
        signal_malfunction: bool = False,
        vehicle_mix: Optional[Dict[str, float]] = None,
        algorithms_to_compare: Optional[List[str]] = None
    ):
        self.scenario_type = scenario_type.upper()
        self.name = name or f"Scenario_{self.scenario_type}"
        self.city_id = city_id
        self.intersection_id = intersection_id
        self.duration_seconds = max(60, min(1800, duration_seconds))
        self.volume_multiplier = max(0.2, min(3.0, volume_multiplier))
        self.closed_approaches = closed_approaches or []
        self.accident_approach = accident_approach
        self.accident_severity = max(0.1, min(0.9, accident_severity))
        self.emergency_arrival_time_sec = emergency_arrival_time_sec
        self.camera_failure = camera_failure
        self.sensor_failure = sensor_failure
        self.network_latency_ms = max(0, min(5000, network_latency_ms))
        self.signal_malfunction = signal_malfunction

        # Vehicle modal split (default: 50% cars, 25% 2-wheelers, 15% buses, 10% trucks)
        self.vehicle_mix = vehicle_mix or {
            "car": 0.50,
            "two_wheeler": 0.25,
            "bus": 0.15,
            "truck": 0.10
        }

        # Algorithms to benchmark
        self.algorithms_to_compare = algorithms_to_compare or [
            "FIXED_TIME",
            "WEBSTER_ADAPTIVE",
            "AI_PREDICTIVE"
        ]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "scenario_type": self.scenario_type,
            "name": self.name,
            "city_id": self.city_id,
            "intersection_id": self.intersection_id,
            "duration_seconds": self.duration_seconds,
            "volume_multiplier": self.volume_multiplier,
            "closed_approaches": self.closed_approaches,
            "accident_approach": self.accident_approach,
            "accident_severity": self.accident_severity,
            "emergency_arrival_time_sec": self.emergency_arrival_time_sec,
            "camera_failure": self.camera_failure,
            "sensor_failure": self.sensor_failure,
            "network_latency_ms": self.network_latency_ms,
            "signal_malfunction": self.signal_malfunction,
            "vehicle_mix": self.vehicle_mix,
            "algorithms_to_compare": self.algorithms_to_compare
        }

    @classmethod
    def get_preset_scenarios(cls) -> List[Dict[str, Any]]:
        """Returns built-in preset scenarios covering core emergency, weather, and surge events."""
        return [
            {
                "id": "PRESET_PEAK_SURGE",
                "name": "Evening Peak Traffic Surge (+60%)",
                "scenario_type": "VOLUME_SURGE",
                "volume_multiplier": 1.60,
                "duration_seconds": 360,
                "description": "Simulates 60% unforecasted volume surge during evening rush hour."
            },
            {
                "id": "PRESET_ROAD_CLOSURE",
                "name": "North Approach Emergency Road Closure",
                "scenario_type": "ROAD_CLOSURE",
                "closed_approaches": ["north_approach"],
                "duration_seconds": 300,
                "description": "Completely seals North approach to simulate water-pipe burst or construction."
            },
            {
                "id": "PRESET_ACCIDENT",
                "name": "Multi-Vehicle Collision on East Corridor",
                "scenario_type": "ACCIDENT",
                "accident_approach": "east_approach",
                "accident_severity": 0.70,
                "duration_seconds": 360,
                "description": "Reduces East approach road capacity by 70% due to an overturned vehicle."
            },
            {
                "id": "PRESET_AMBULANCE",
                "name": "Emergency Ambulance Priority Dispatch",
                "scenario_type": "AMBULANCE_PREEMPTION",
                "emergency_arrival_time_sec": 45,
                "duration_seconds": 240,
                "description": "Injects an ambulance arrival at second 45 requiring green-wave preemption."
            },
            {
                "id": "PRESET_SENSOR_FAULT",
                "name": "Dual Camera Blindness & Sensor Glitch",
                "scenario_type": "CAMERA_FAILURE",
                "camera_failure": True,
                "duration_seconds": 300,
                "description": "Simulates sudden camera occlusion / network disconnect forcing fail-safe fallback."
            }
        ]
