"""
evaluate_performance.py
-----------------------
CPS Mini Project: Smart Traffic Signal Control System
Author: Mujjamil Hajju

Headless Performance Benchmark & Comparison Tool.
Compares Adaptive CPS Signal Control vs Traditional Fixed-Time Control across:
  - Low Traffic (low arrival rate)
  - Medium Traffic (balanced arrival)
  - Congested / Asymmetric Traffic (one heavy road, others light)
  - High Rush-Hour Traffic

Generates statistical analysis and high-resolution comparison graphs.
"""

import random
import time
from sensor_simulator import SensorSimulator
from traffic_controller import TrafficController, MODE_ADAPTIVE, MODE_FIXED

class HeadlessVehicle:
    """Lightweight vehicle representation for rapid mathematical benchmarking."""
    def __init__(self, direction, speed=2.5, is_emergency=False):
        self.direction = direction
        self.is_emergency = is_emergency
        self.speed = speed
        self.waiting = False
        self.passed = False
        self.done = False
        self.wait_time = 0.0
        self.dist_to_stop = 200.0  # arbitrary starting distance in pixels

    def step(self, is_green, queue_pos, dt):
        if self.done:
            return
        gap = queue_pos * 40.0
        if self.dist_to_stop <= gap and not is_green and not self.passed:
            self.waiting = True
            self.wait_time += dt
        else:
            self.waiting = False
            self.dist_to_stop -= self.speed * 60 * dt
            if self.dist_to_stop <= 0 and not self.passed:
                self.passed = True
            if self.dist_to_stop <= -250:
                self.done = True


def simulate_scenario(mode, scenario_name, duration_sec=120, spawn_rates=(2.0, 2.0, 2.0, 2.0)):
    """
    Simulate traffic under given mode and arrival rates.
    spawn_rates: average seconds between vehicle arrivals for [North, East, South, West]
    """
    random.seed(42)  # reproducible comparison
    controller = TrafficController(mode=mode)
    sensor = SensorSimulator()
    vehicles = []

    dt = 0.1  # 100ms simulation time-step
    sim_time = 0.0
    spawn_timers = [0.0] * 4

    history_queues = []
    
    while sim_time < duration_sec:
        sim_time += dt

        # Spawn arrivals
        for d in range(4):
            spawn_timers[d] += dt
            if spawn_timers[d] >= spawn_rates[d]:
                vehicles.append(HeadlessVehicle(direction=d))
                spawn_timers[d] = 0.0

        # Sensor update
        sensor.update(vehicles)

        # Controller decision
        controller.update(dt, sensor)

        # Queue tracking
        queues = {d: [v for v in vehicles if v.waiting and v.direction == d] for d in range(4)}
        total_waiting = sum(len(q) for q in queues.values())
        history_queues.append(total_waiting)

        # Vehicle updates
        for d, q_list in queues.items():
            for idx, v in enumerate(q_list):
                v._cached_pos = idx

        for v in vehicles:
            pos = getattr(v, '_cached_pos', 0)
            was_passed = v.passed
            v.step(controller.signals[v.direction].is_green, pos, dt)
            if v.passed and not was_passed:
                controller.record_vehicle_passed(v.direction, wait_time=v.wait_time)

        # Cleanup done vehicles
        vehicles = [v for v in vehicles if not v.done]

    avg_queue = sum(history_queues) / len(history_queues) if history_queues else 0
    return {
        "scenario": scenario_name,
        "mode": mode,
        "vehicles_passed": controller.total_vehicles_passed(),
        "avg_wait_time": controller.average_wait_time(),
        "avg_queue": round(avg_queue, 2),
        "signal_changes": controller.signal_changes,
    }


def main():
    print("=" * 70)
    print("  CYBER-PHYSICAL SYSTEMS (CPS) TRAFFIC SIGNAL CONTROL BENCHMARK")
    print("  Student: Mujjamil Hajju")
    print("=" * 70)
    print("\nRunning comparative simulations (Adaptive CPS vs Fixed-Time)...")

    scenarios = [
        ("Balanced Medium", (2.5, 2.5, 2.5, 2.5)),
        ("Asymmetric Rush (Heavy North)", (0.9, 4.0, 4.0, 4.0)),
        ("High Congestion (All Roads)", (1.2, 1.2, 1.2, 1.2)),
    ]

    results_fixed = []
    results_adaptive = []

    for name, rates in scenarios:
        res_f = simulate_scenario(MODE_FIXED, name, duration_sec=120, spawn_rates=rates)
        res_a = simulate_scenario(MODE_ADAPTIVE, name, duration_sec=120, spawn_rates=rates)
        results_fixed.append(res_f)
        results_adaptive.append(res_a)

    print("\n" + "-" * 75)
    print(f"{'Scenario':<26} | {'Strategy':<14} | {'Passed':<8} | {'Avg Wait (s)':<12} | {'Avg Queue':<10}")
    print("-" * 75)

    for f, a in zip(results_fixed, results_adaptive):
        print(f"{f['scenario']:<26} | Fixed-Time     | {f['vehicles_passed']:<8} | {f['avg_wait_time']:<12.2f} | {f['avg_queue']:<10.1f}")
        print(f"{'':<26} | Adaptive (CPS) | {a['vehicles_passed']:<8} | {a['avg_wait_time']:<12.2f} | {a['avg_queue']:<10.1f}")
        
        # Improvement calculation
        wait_diff = ((f['avg_wait_time'] - a['avg_wait_time']) / f['avg_wait_time'] * 100) if f['avg_wait_time'] > 0 else 0
        print(f"   --> CPS Improvement: {wait_diff:+.1f}% wait-time reduction!")
        print("-" * 75)

    # Attempt to plot graphs if matplotlib is installed
    try:
        import matplotlib.pyplot as plt
        import numpy as np

        sc_names = [s[0] for s in scenarios]
        x = np.arange(len(sc_names))
        width = 0.35

        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5))

        # Chart 1: Average Waiting Time
        f_waits = [r['avg_wait_time'] for r in results_fixed]
        a_waits = [r['avg_wait_time'] for r in results_adaptive]

        ax1.bar(x - width/2, f_waits, width, label='Traditional Fixed-Time', color='#e74c3c')
        ax1.bar(x + width/2, a_waits, width, label='Smart CPS (Adaptive)', color='#2ecc71')
        ax1.set_ylabel('Average Wait Time (seconds)')
        ax1.set_title('Vehicle Waiting Time (Lower is Better)')
        ax1.set_xticks(x)
        ax1.set_xticklabels(sc_names, rotation=10)
        ax1.legend()
        ax1.grid(axis='y', linestyle='--', alpha=0.5)

        # Chart 2: Vehicle Throughput
        f_passed = [r['vehicles_passed'] for r in results_fixed]
        a_passed = [r['vehicles_passed'] for r in results_adaptive]

        ax2.bar(x - width/2, f_passed, width, label='Traditional Fixed-Time', color='#e74c3c')
        ax2.bar(x + width/2, a_passed, width, label='Smart CPS (Adaptive)', color='#3498db')
        ax2.set_ylabel('Total Vehicles Passed')
        ax2.set_title('Intersection Throughput (Higher is Better)')
        ax2.set_xticks(x)
        ax2.set_xticklabels(sc_names, rotation=10)
        ax2.legend()
        ax2.grid(axis='y', linestyle='--', alpha=0.5)

        plt.suptitle("Smart Traffic Signal Control System (CPS vs Fixed-Time)\nB.Tech Mini Project - Mujjamil Hajju", fontsize=13, weight='bold')
        plt.tight_layout()
        out_path = "performance_comparison.png"
        plt.savefig(out_path, dpi=200)
        print(f"\n[+] Matplotlib comparison chart saved successfully as: '{out_path}'")
    except ImportError:
        print("\n[!] Note: matplotlib not detected in current path. Install matplotlib to generate graphical plots.")

    print("\nBenchmark completed successfully.")

if __name__ == "__main__":
    main()
