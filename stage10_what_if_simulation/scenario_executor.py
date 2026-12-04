"""
stage10_what_if_simulation/scenario_executor.py
------------------------------------------------
Stage 10: Sandboxed Discrete-Event Scenario Execution Engine.

Simulates time steps [0 .. duration_seconds] in a completely isolated environment.
Zero side-effects on physical hardware, real APIs, or production database singletons.
"""

import math
import random
from typing import Dict, List, Any, Optional

from .scenario_configuration import ScenarioConfiguration
from .algorithm_comparator import AlgorithmComparator
from .simulation_metrics import SimulationMetricsCalculator

class ScenarioExecutor:
    """
    Executes discrete-event traffic simulations for a configured what-if scenario.
    """

    def __init__(self):
        self.comparator = AlgorithmComparator()
        self.metrics_calculator = SimulationMetricsCalculator()

    def run_simulation(
        self,
        config: ScenarioConfiguration,
        algorithm_name: str,
        seed: int = 42
    ) -> Dict[str, Any]:
        """
        Execute an isolated simulation run for a single control algorithm.
        """
        # Ensure determinism across comparative runs
        rng = random.Random(seed)

        approaches = ["north_approach", "south_approach", "east_approach", "west_approach"]
        queues = {app: 5.0 for app in approaches}
        wait_times = {app: 10.0 for app in approaches}

        # Nominal arrival rates (veh/sec)
        base_arrival_rates = {
            "north_approach": 0.40 * config.volume_multiplier,
            "south_approach": 0.35 * config.volume_multiplier,
            "east_approach": 0.50 * config.volume_multiplier,
            "west_approach": 0.30 * config.volume_multiplier
        }

        # Apply Scenario Modifiers
        if config.scenario_type == "ROAD_CLOSURE" and config.closed_approaches:
            for c_app in config.closed_approaches:
                if c_app in base_arrival_rates:
                    base_arrival_rates[c_app] = 0.0
                    queues[c_app] = 0.0

        saturation_flow_rate = 0.50  # veh/sec discharge per lane during green

        time_steps = []
        ev_arrival_sec = config.emergency_arrival_time_sec
        ev_cleared_sec = None

        cycle_duration = 60
        current_phase_idx = 0
        time_in_phase = 0.0

        # Initial allocation
        predicted_rates = dict(base_arrival_rates)
        phase_splits = self.comparator.compute_phase_allocation(
            algorithm_name, queues, predicted_rates, cycle_length_sec=float(cycle_duration)
        )

        for t in range(config.duration_seconds):
            # 1. Update cycle allocations at cycle boundaries
            if t % cycle_duration == 0 and t > 0:
                # Add synthetic noise to predicted rates
                for app in approaches:
                    predicted_rates[app] = max(0.05, base_arrival_rates[app] * rng.uniform(0.9, 1.1))

                phase_splits = self.comparator.compute_phase_allocation(
                    algorithm_name, queues, predicted_rates, cycle_length_sec=float(cycle_duration)
                )
                current_phase_idx = 0
                time_in_phase = 0.0

            active_approach = approaches[current_phase_idx % len(approaches)]
            current_allocated_green = phase_splits.get(active_approach, 15.0)

            # 2. Check for Emergency Preemption
            if ev_arrival_sec is not None and t >= ev_arrival_sec and ev_cleared_sec is None:
                if algorithm_name in ("WEBSTER_ADAPTIVE", "AI_PREDICTIVE"):
                    # Preemptively force active approach to emergency corridor
                    active_approach = "north_approach"
                    if t >= ev_arrival_sec + 8:  # 8s to clear corridor
                        ev_cleared_sec = t
                else:
                    # FIXED_TIME does not preempt; EV must wait through normal cycle
                    if t >= ev_arrival_sec + 28:
                        ev_cleared_sec = t

            # 3. Simulate Vehicle Arrivals
            for app in approaches:
                if config.scenario_type == "ROAD_CLOSURE" and app in config.closed_approaches:
                    continue
                # Poisson arrival proxy
                rate = base_arrival_rates[app]
                # Peak spike modifier
                if config.scenario_type == "PEAK_HOUR_SPIKE" and (t >= 60 and t <= 180):
                    rate *= 1.8

                arrivals = 1 if rng.random() < rate else 0
                queues[app] += arrivals

            # 4. Simulate Vehicle Discharges on Active Approach
            discharged = 0
            if time_in_phase < current_allocated_green:
                # Green interval active
                effective_discharge = saturation_flow_rate
                # Accident capacity reduction modifier
                if config.scenario_type == "ACCIDENT" and active_approach == config.accident_approach:
                    effective_discharge *= (1.0 - config.accident_severity)

                if queues[active_approach] > 0 and rng.random() < effective_discharge:
                    queues[active_approach] = max(0.0, queues[active_approach] - 1.0)
                    discharged = 1

            # Advance phase timer
            time_in_phase += 1.0
            if time_in_phase >= (current_allocated_green + self.comparator.YELLOW_CLEARANCE_S):
                current_phase_idx = (current_phase_idx + 1) % len(approaches)
                time_in_phase = 0.0

            # 5. Update Waiting Times
            for app in approaches:
                if queues[app] > 0:
                    wait_times[app] += 1.0
                else:
                    wait_times[app] = max(0.0, wait_times[app] - 0.5)

            total_q = sum(queues.values())
            avg_w = sum(wait_times.values()) / max(len(wait_times), 1)

            time_steps.append({
                "second": t,
                "total_queue_veh": round(total_q, 1),
                "avg_wait_sec": round(avg_w, 1),
                "discharged_veh": discharged,
                "active_approach": active_approach
            })

        # Calculate KPIs
        metrics = self.metrics_calculator.calculate_metrics(
            time_steps, ev_arrival_sec=ev_arrival_sec, ev_cleared_sec=ev_cleared_sec
        )

        return {
            "algorithm": algorithm_name,
            "scenario_type": config.scenario_type,
            "metrics": metrics,
            "sample_time_steps": time_steps[::max(1, len(time_steps) // 20)]  # 20 telemetry snapshots
        }
