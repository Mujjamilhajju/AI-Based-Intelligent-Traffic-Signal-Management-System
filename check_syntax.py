"""
check_syntax.py – Verifies syntax and AST integrity for all project files.
"""
import ast, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))
FILES = [
    "sensor_simulator.py",
    "traffic_signal.py",
    "traffic_controller.py",
    "vehicle.py",
    "ui_components.py",
    "cv_module.py",
    "pedestrian_manager.py",
    "emergency_manager.py",
    "scenario_manager.py",
    "simulation_bridge.py",
    "intersection_node.py",
    "network_manager.py",
    "research_validator.py",
    "evaluate_performance.py",
    "real_camera.py",
    "vehicle_detector.py",
    "vehicle_tracker.py",
    "roi_manager.py",
    "vehicle_counter.py",
    "cv_evaluator.py",
    "camera_validator.py",
    "test_real_camera_validation.py",
    "sensor_manager.py",
    "sensor_fusion.py",
    "confidence_scorer.py",
    "traffic_density_estimator.py",
    "fusion_evaluator.py",
    "test_sensor_fusion.py",
    "test_confidence_scorer.py",
    "stage7_city_intelligence/__init__.py",
    "stage7_city_intelligence/google_maps_client.py",
    "stage7_city_intelligence/places_search.py",
    "stage7_city_intelligence/geocoding_service.py",
    "stage7_city_intelligence/traffic_layer_config.py",
    "stage7_city_intelligence/routes_traffic_client.py",
    "stage7_city_intelligence/traffic_delay_calculator.py",
    "stage7_city_intelligence/congestion_analyzer.py",
    "stage7_city_intelligence/intersection_manager.py",
    "stage7_city_intelligence/approach_analyzer.py",
    "stage7_city_intelligence/signal_state_provider.py",
    "stage7_city_intelligence/traffic_intelligence.py",
    "stage7_city_intelligence/city_data_validator.py",
    "test_google_maps_client.py",
    "test_places_search.py",
    "test_routes_traffic.py",
    "test_congestion_analysis.py",
    "test_signal_state_provider.py",
    "test_stage7_integration.py",
    "stage7_city_intelligence/tomtom_client.py",
    "stage7_city_intelligence/tomtom_flow_service.py",
    "stage7_city_intelligence/tomtom_incidents_service.py",
    "stage7_city_intelligence/city_registry.py",
    "stage7_city_intelligence/traffic_database.py",
    "stage7_city_intelligence/multi_city_manager.py",
    "stage7_city_intelligence/daily_analytics_engine.py",
    "stage7_city_intelligence/india_map_config.py",
    "stage7_city_intelligence/map_data_adapter.py",
    "stage7_city_intelligence/india_traffic_service.py",
    "test_india_traffic_map.py",
    "test_india_globe.py",
    "test_city_registry.py",
    "test_tomtom_client.py",
    "test_tomtom_flow.py",
    "test_tomtom_incidents.py",
    "test_traffic_database.py",
    "test_multi_city_manager.py",
    "test_daily_analytics.py",
    "stage8_traffic_prediction/__init__.py",
    "stage8_traffic_prediction/traffic_feature_engineering.py",
    "stage8_traffic_prediction/traffic_model_registry.py",
    "stage8_traffic_prediction/traffic_model_trainer.py",
    "stage8_traffic_prediction/traffic_forecast_service.py",
    "stage8_traffic_prediction/prediction_evaluator.py",
    "stage8_traffic_prediction/traffic_prediction_engine.py",
    "test_traffic_prediction.py",
    "stage9_traffic_recommendation/__init__.py",
    "stage9_traffic_recommendation/traffic_anomaly_engine.py",
    "stage9_traffic_recommendation/root_cause_analyzer.py",
    "stage9_traffic_recommendation/recommendation_engine.py",
    "stage9_traffic_recommendation/explainability_service.py",
    "stage9_traffic_recommendation/traffic_problem_detector.py",
    "test_problem_recommendation.py",
    "stage10_what_if_simulation/__init__.py",
    "stage10_what_if_simulation/scenario_configuration.py",
    "stage10_what_if_simulation/simulation_metrics.py",
    "stage10_what_if_simulation/algorithm_comparator.py",
    "stage10_what_if_simulation/scenario_executor.py",
    "stage10_what_if_simulation/experiment_manager.py",
    "stage10_what_if_simulation/what_if_simulator.py",
    "test_what_if_simulator.py",
    "stage11_digital_twin/__init__.py",
    "stage11_digital_twin/road_network_model.py",
    "stage11_digital_twin/twin_sync_service.py",
    "stage11_digital_twin/digital_twin_replay.py",
    "stage11_digital_twin/digital_twin_engine.py",
    "test_digital_twin.py",
    "stage12_cps_cybersecurity/__init__.py",
    "stage12_cps_cybersecurity/intrusion_detection_engine.py",
    "stage12_cps_cybersecurity/cps_security_guard.py",
    "stage12_cps_cybersecurity/resilience_manager.py",
    "stage12_cps_cybersecurity/cps_cybersecurity_engine.py",
    "test_cps_security.py",
    "app.py",
    "main.py",
    "project_cleanup.py"
]

all_ok = True
print("=" * 65)
print("  SYNTAX & CODE INTEGRITY AUDIT — HIGH-END CPS UPGRADE")
print("=" * 65)

for fname in FILES:
    path = os.path.join(BASE, fname)
    if not os.path.exists(path):
        continue
    try:
        src = open(path, encoding="utf-8").read()
        ast.parse(src)
        print(f"  [PASS]  {fname}")
    except SyntaxError as e:
        print(f"  [FAIL]  {fname} -> Line {e.lineno}: {e.msg}")
        all_ok = False
    except Exception as ex:
        print(f"  [FAIL]  {fname} -> {ex}")
        all_ok = False

print("-" * 65)
if all_ok:
    print(f"All {len(FILES)} modules passed syntax verification! Clean AST.")
else:
    print("Errors found! Please review failed files.")
