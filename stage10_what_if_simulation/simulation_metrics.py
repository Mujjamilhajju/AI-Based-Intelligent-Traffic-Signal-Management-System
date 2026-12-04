"""
stage10_what_if_simulation/simulation_metrics.py
------------------------------------------------
Stage 10: Performance Measurement & Environmental Impact Calculator.

Calculates key ITS / CPS evaluation metrics:
 - Average & Maximum Waiting Time (seconds)
 - Average & Maximum Queue Length (vehicles)
 - Vehicle Throughput (vehicles per hour)
 - Congestion Index CI = (actual_travel_time - free_flow_time) / free_flow_time
 - Emergency Vehicle Delay (seconds)
 - Estimated Fuel Consumption:
     F = (idle_seconds * 0.00045) + (stop_and_go_events * 0.012) [Liters]
 - Estimated Carbon Emissions:
     CO2 = F * 2.31 [kg CO2 equivalent for gasoline/diesel mix]
"""

from typing import Dict, List, Any

class SimulationMetricsCalculator:
    """
    Computes statistical and environmental performance indicators for a simulation run.
    """

    IDLE_FUEL_RATE_L_PER_SEC = 0.00045     # ~1.62 Liters / hour idling
    STOP_GO_FUEL_PENALTY_L = 0.012        # Liters consumed per stop-and-go acceleration cycle
    CO2_EMISSION_FACTOR_KG_PER_L = 2.31   # kg CO2 per liter of fuel

    def calculate_metrics(
        self,
        time_steps: List[Dict[str, Any]],
        ev_arrival_sec: int = None,
        ev_cleared_sec: int = None
    ) -> Dict[str, Any]:
        """
        Aggregate fine-grained time-step observations into high-level KPIs.
        """
        if not time_steps:
            return self._empty_metrics()

        total_waits = []
        queue_lengths = []
        discharged_total = 0
        total_idle_seconds = 0.0
        total_stop_go_events = 0

        for step in time_steps:
            q = step.get("total_queue_veh", 0)
            w = step.get("avg_wait_sec", 0.0)
            d = step.get("discharged_veh", 0)

            queue_lengths.append(q)
            total_waits.append(w)
            discharged_total += d

            # Fuel proxies
            total_idle_seconds += (q * 1.0)  # Each vehicle queued for 1s incurs idling
            total_stop_go_events += d        # Each cleared vehicle accelerated from queue

        duration_sec = len(time_steps)
        avg_wait = sum(total_waits) / max(len(total_waits), 1)
        max_wait = max(total_waits) if total_waits else 0.0
        avg_queue = sum(queue_lengths) / max(len(queue_lengths), 1)
        max_queue = max(queue_lengths) if queue_lengths else 0

        # Throughput in veh/hr
        throughput_vph = (discharged_total / max(duration_sec, 1)) * 3600.0

        # Congestion Index: normalized against nominal 15s free-flow wait
        nominal_free_flow_wait = 15.0
        congestion_index = max(0.0, (avg_wait - nominal_free_flow_wait) / nominal_free_flow_wait)

        # Emergency vehicle delay
        ev_delay = 0.0
        if ev_arrival_sec is not None and ev_cleared_sec is not None:
            ev_delay = max(0.0, float(ev_cleared_sec - ev_arrival_sec))

        # Fuel & Emissions
        fuel_liters = (total_idle_seconds * self.IDLE_FUEL_RATE_L_PER_SEC) + (total_stop_go_events * self.STOP_GO_FUEL_PENALTY_L)
        emissions_kg = fuel_liters * self.CO2_EMISSION_FACTOR_KG_PER_L

        return {
            "duration_seconds": duration_sec,
            "average_waiting_time_sec": round(avg_wait, 2),
            "max_waiting_time_sec": round(max_wait, 2),
            "average_queue_length_veh": round(avg_queue, 2),
            "max_queue_length_veh": max_queue,
            "vehicle_throughput_vph": round(throughput_vph, 1),
            "congestion_index": round(congestion_index, 2),
            "emergency_vehicle_delay_sec": round(ev_delay, 1),
            "estimated_fuel_consumption_liters": round(fuel_liters, 3),
            "estimated_emissions_kg_co2": round(emissions_kg, 3),
            "total_vehicles_cleared": discharged_total
        }

    def _empty_metrics(self) -> Dict[str, Any]:
        return {
            "duration_seconds": 0,
            "average_waiting_time_sec": 0.0,
            "max_waiting_time_sec": 0.0,
            "average_queue_length_veh": 0.0,
            "max_queue_length_veh": 0,
            "vehicle_throughput_vph": 0.0,
            "congestion_index": 0.0,
            "emergency_vehicle_delay_sec": 0.0,
            "estimated_fuel_consumption_liters": 0.0,
            "estimated_emissions_kg_co2": 0.0,
            "total_vehicles_cleared": 0
        }
