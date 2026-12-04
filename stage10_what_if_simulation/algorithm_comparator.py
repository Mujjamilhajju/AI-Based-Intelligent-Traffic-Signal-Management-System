"""
stage10_what_if_simulation/algorithm_comparator.py
--------------------------------------------------
Stage 10: Multi-Algorithm Benchmark & Execution Core.

Compares:
 1. FIXED_TIME: Static equal split (e.g. 15.0s per phase) regardless of demand.
 2. WEBSTER_ADAPTIVE: Real-time reactive proportional split based on current queue.
 3. AI_PREDICTIVE: Proactive predictive split based on anticipated horizon volume & Greenshields shockwaves.
"""

from typing import Dict, List, Any

class AlgorithmComparator:
    """
    Executes identical traffic arrival streams against different control policies
    under strictly enforced CPS safety bounds (5.0s <= G <= 25.0s, yellow 3.0s).
    """

    MIN_GREEN_S = 5.0
    MAX_GREEN_S = 25.0
    YELLOW_CLEARANCE_S = 3.0

    def compute_phase_allocation(
        self,
        algorithm_name: str,
        approach_queues: Dict[str, float],
        predicted_arrival_rates: Dict[str, float],
        cycle_length_sec: float = 60.0
    ) -> Dict[str, float]:
        """
        Calculates green-time split per approach for the selected control policy.
        """
        approaches = list(approach_queues.keys())
        num_approaches = max(1, len(approaches))
        lost_time_total = num_approaches * self.YELLOW_CLEARANCE_S
        effective_green_budget = max(float(num_approaches * self.MIN_GREEN_S), cycle_length_sec - lost_time_total)

        splits = {}

        if algorithm_name == "FIXED_TIME":
            # Static equal split
            nominal_g = effective_green_budget / num_approaches
            clamped_g = max(self.MIN_GREEN_S, min(self.MAX_GREEN_S, nominal_g))
            for app in approaches:
                splits[app] = round(clamped_g, 1)

        elif algorithm_name == "WEBSTER_ADAPTIVE":
            # Proportional to instantaneous queue
            total_q = sum(approach_queues.values())
            if total_q <= 0:
                nominal_g = effective_green_budget / num_approaches
                for app in approaches:
                    splits[app] = round(max(self.MIN_GREEN_S, min(self.MAX_GREEN_S, nominal_g)), 1)
            else:
                for app in approaches:
                    fraction = approach_queues[app] / total_q
                    raw_g = fraction * effective_green_budget
                    clamped_g = max(self.MIN_GREEN_S, min(self.MAX_GREEN_S, raw_g))
                    splits[app] = round(clamped_g, 1)

        elif algorithm_name in ("AI_PREDICTIVE", "OPTIMIZED_TIMING"):
            # Proactive hybrid: 60% predictive arrival rate + 40% current queue
            blended_weights = {}
            for app in approaches:
                pred_lambda = predicted_arrival_rates.get(app, 0.5)
                cur_q = approach_queues.get(app, 0.0)
                # Normalize weight
                blended_weights[app] = (0.60 * pred_lambda * 30.0) + (0.40 * cur_q)

            total_weight = sum(blended_weights.values())
            if total_weight <= 0:
                nominal_g = effective_green_budget / num_approaches
                for app in approaches:
                    splits[app] = round(max(self.MIN_GREEN_S, min(self.MAX_GREEN_S, nominal_g)), 1)
            else:
                for app in approaches:
                    fraction = blended_weights[app] / total_weight
                    raw_g = fraction * effective_green_budget
                    clamped_g = max(self.MIN_GREEN_S, min(self.MAX_GREEN_S, raw_g))
                    splits[app] = round(clamped_g, 1)

        else:
            # Fallback safe equal split
            for app in approaches:
                splits[app] = round(max(self.MIN_GREEN_S, min(self.MAX_GREEN_S, 15.0)), 1)

        return splits
