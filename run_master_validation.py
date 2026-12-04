"""
run_master_validation.py
------------------------
Master End-to-End Validation & Research Certification Harness.
Runs all automated test suites across every CPS upgrade module.

Suites Executed:
  1. Stage 2: Research Validation & Multi-Seed Statistics (test_stage2_research.py)
  2. Stage 3: Adaptive Control & Safety Interlocks (test_stage3_adaptive.py)
  3. Stage 3: Camera Calibration & Detection Accuracy (test_stage3_camera.py)
  4. Stage 4: Emergency Preemption & Lifecycle (test_stage4_emergency.py)
  5. Stage 5: CPS Fault Recovery & Fallback (test_stage5_faults.py)
  6. Stage 5: Unified Command Center & API Gateway (test_stage5_bridge.py)
  7. Stage 6: Multi-Intersection Arterial Coordination (test_stage6_network.py)
  8. Master Safety & Invariant Regression Suite (test_safety_regression.py)
"""

import subprocess
import sys
import time
import os

TEST_SCRIPTS = [
    ("Stage 1: Real-World Camera Validation Suite",          "test_real_camera_validation.py"),
    ("Stage 2: Research Statistics & Multi-Seed Validation", "test_stage2_research.py"),
    ("Stage 3: Adaptive Control Bounds & Safety Interlocks", "test_stage3_adaptive.py"),
    ("Stage 3: Camera Calibration & Detection Accuracy",     "test_stage3_camera.py"),
    ("Stage 4: Emergency Vehicle Priority & Lifecycle",      "test_stage4_emergency.py"),
    ("Stage 5: CPS Fault Injection & Heartbeat Recovery",   "test_stage5_faults.py"),
    ("Stage 5: Unified Command Center & API Gateway Bridge", "test_stage5_bridge.py"),
    ("Stage 6: Multi-Intersection Arterial Coordination",   "test_stage6_network.py"),
    ("Stage 2: Multi-Modal Sensor Fusion Engine Suite",      "test_sensor_fusion.py"),
    ("Stage 2: Confidence Scoring & Signal Timing Bounds",   "test_confidence_scorer.py"),
    ("Stage 7: Google Maps Platform Core & Network Security", "test_google_maps_client.py"),
    ("Stage 7: Places API Autocomplete & Landmark Search",    "test_places_search.py"),
    ("Stage 7: Routes API Traffic-Aware & Speed Intervals",   "test_routes_traffic.py"),
    ("Stage 7: Arterial Delay & Congestion Tier Analytics",   "test_congestion_analysis.py"),
    ("Stage 7: Municipal Signal State Provider & Fail-Safe",  "test_signal_state_provider.py"),
    ("Stage 7: City Traffic Intelligence End-to-End Suite",   "test_stage7_integration.py"),
    ("Stage 7.2: Declarative Multi-City Registry",           "test_city_registry.py"),
    ("Stage 7.2: TomTom API Client & Caching",               "test_tomtom_client.py"),
    ("Stage 7.2: TomTom Flow Speed & Delay Service",         "test_tomtom_flow.py"),
    ("Stage 7.2: TomTom Incidents & Severity Service",       "test_tomtom_incidents.py"),
    ("Stage 7.2: Traffic Database 10-Table Engine",          "test_traffic_database.py"),
    ("Stage 7.2: Multi-City Manager & Telemetry",            "test_multi_city_manager.py"),
    ("Stage 7.2: Daily Traffic Analytics Engine",            "test_daily_analytics.py"),
    ("Stage 7.3: Interactive India Traffic Intelligence Map", "test_india_traffic_map.py"),
    ("Stage 7.3: Interactive 3D India Globe Visualization", "test_india_globe.py"),
    ("Stage 8: AI-Powered Traffic Prediction Engine",         "test_traffic_prediction.py"),
    ("Stage 9: AI Problem Detection & Recommendation Engine", "test_problem_recommendation.py"),
    ("Stage 10: What-If Scenario Simulator",                 "test_what_if_simulator.py"),
    ("Stage 11: City-Level Traffic Digital Twin",             "test_digital_twin.py"),
    ("Stage 12: AI Cybersecurity & CPS Resilience Engine",   "test_cps_security.py"),
    ("Master: Comprehensive CPS Safety Regression Suite",   "test_safety_regression.py"),
]

def main():
    print("=" * 80)
    print("  SMART TRAFFIC SIGNAL CONTROL SYSTEM — CPS RESEARCH VALIDATION HARNESS")
    print("  Student : Mujjamil Hajju")
    print("  Degree  : B.Tech Computer Science & Information Technology")
    print("=" * 80)

    start_time = time.time()
    total_suites = len(TEST_SCRIPTS)
    passed_suites = 0
    failed_suites = []

    dir_path = os.path.dirname(os.path.abspath(__file__))

    for idx, (title, script_name) in enumerate(TEST_SCRIPTS, 1):
        print(f"\n[{idx}/{total_suites}] Executing {title} ({script_name})...")
        script_full_path = os.path.join(dir_path, script_name)

        t0 = time.time()
        res = subprocess.run([sys.executable, script_full_path], cwd=dir_path, capture_output=True, text=True)
        dur = round(time.time() - t0, 2)

        if res.returncode == 0:
            passed_suites += 1
            print(f"  [SUCCESS] {script_name} completed in {dur}s.")
        else:
            failed_suites.append((script_name, res.stderr or res.stdout))
            print(f"  [FAILURE] {script_name} failed (exit code {res.returncode}) in {dur}s.")
            print(res.stdout[-300:] if res.stdout else "")
            print(res.stderr[-300:] if res.stderr else "")

    total_duration = round(time.time() - start_time, 2)

    print("\n" + "=" * 80)
    print(f"  FINAL SUMMARY: {passed_suites}/{total_suites} TEST SUITES PASSED ({round(passed_suites/total_suites*100, 1)}%)")
    print(f"  TOTAL DURATION: {total_duration}s")

    if not failed_suites:
        print("\n  >>> ALL SYSTEM CAPABILITIES FULLY CERTIFIED & FUNCTIONAL <<<")
    else:
        print(f"\n  FAILURES DETECTED IN {len(failed_suites)} SUITES:")
        for name, err in failed_suites:
            print(f"    - {name}")

    print("=" * 80)
    return 0 if not failed_suites else 1

if __name__ == "__main__":
    sys.exit(main())
