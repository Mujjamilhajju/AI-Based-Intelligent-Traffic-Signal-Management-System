"""
app.py
------
Local Web Server & Telemetry API Gateway for CPS Enterprise Traffic Dashboard.
Synchronizes Python CPS simulation with the browser dashboard via REST endpoints.

Usage:
    python app.py
"""

import http.server
import socketserver
import webbrowser
import os
import threading
import time
import json
import gzip

from simulation_bridge import get_simulation_bridge
from camera_validator import get_camera_validator
from fusion_evaluator import get_fusion_evaluator
import urllib.parse
from stage7_city_intelligence import (
    get_google_maps_client,
    get_places_service,
    get_intersection_manager,
    get_approach_analyzer,
    get_signal_state_provider,
    TrafficIntelligenceEngine,
    CityDataValidator,
    get_city_registry,
    get_multi_city_manager,
    DailyAnalyticsEngine,
    get_india_traffic_service
)
from stage8_traffic_prediction import get_traffic_prediction_engine
from stage9_traffic_recommendation import get_traffic_problem_detector
from stage10_what_if_simulation import get_what_if_simulator
from stage11_digital_twin import get_digital_twin_engine
from stage12_cps_cybersecurity import get_cps_cybersecurity_engine

PORT = 8050
DIRECTORY = os.path.dirname(os.path.abspath(__file__))

def update_env_file(updates: dict):
    """Updates or creates .env with new key-value pairs and updates os.environ."""
    env_path = os.path.join(DIRECTORY, ".env")
    lines = []
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except Exception:
            pass
    elif os.path.exists(os.path.join(DIRECTORY, ".env.template")):
        try:
            with open(os.path.join(DIRECTORY, ".env.template"), "r", encoding="utf-8") as f:
                lines = f.readlines()
        except Exception:
            pass

    keys_to_update = dict(updates)
    new_lines = []
    found_keys = set()

    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            k, _ = stripped.split("=", 1)
            k = k.strip()
            if k in keys_to_update:
                new_lines.append(f"{k}={keys_to_update[k]}\n")
                found_keys.add(k)
                os.environ[k] = keys_to_update[k]
                continue
        new_lines.append(line if line.endswith("\n") else line + "\n")

    for k, v in keys_to_update.items():
        if k not in found_keys:
            new_lines.append(f"{k}={v}\n")
            os.environ[k] = v

    try:
        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
    except Exception as ex:
        print(f"[!] Warning writing .env file: {ex}")


# In-memory compressed cache for instant dashboard delivery
_dashboard_cache = {
    "mtime": 0.0,
    "raw": b"",
    "gzip": b""
}

def get_dashboard_payload(accept_gzip: bool = True):
    global _dashboard_cache
    file_path = os.path.join(DIRECTORY, "dashboard.html")
    try:
        mtime = os.path.getmtime(file_path)
    except Exception:
        mtime = 0.0

    if mtime != _dashboard_cache["mtime"] or not _dashboard_cache["raw"]:
        try:
            with open(file_path, "rb") as f:
                content = f.read()
            _dashboard_cache["raw"] = content
            _dashboard_cache["gzip"] = gzip.compress(content, compresslevel=6)
            _dashboard_cache["mtime"] = mtime
        except Exception:
            pass

    if accept_gzip and _dashboard_cache["gzip"]:
        return _dashboard_cache["gzip"], True
    return _dashboard_cache["raw"], False


class EnterpriseGatewayHandler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def __init__(self, *args, **kwargs):
        kwargs["directory"] = DIRECTORY
        super().__init__(*args, **kwargs)

    def address_string(self):
        # Prevent Windows reverse DNS lookup hangs (getfqdn)
        return str(self.client_address[0])

    def log_message(self, format, *args):
        # High-performance logging: suppress polling noise
        pass

    def _set_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Connection", "close")

    def _send_json_response(self, data, status_code=200):
        try:
            payload = json.dumps(data).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self._set_cors_headers()
            self.end_headers()
            self.wfile.write(payload)
            self.wfile.flush()
        except Exception as e:
            try:
                print(f"[!] Error writing HTTP response: {e}")
            except Exception:
                pass

    def do_OPTIONS(self):
        self.send_response(200)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        try:
            if not any(self.path.startswith(p) for p in ("/api/state", "/api/cv/telemetry", "/api/fusion/telemetry")):
                try:
                    print(f"[HTTP GET] {self.path}", flush=True)
                except Exception:
                    pass

            bridge = get_simulation_bridge()

            clean_path = self.path.split("?")[0]
            if clean_path in ("/", "/dashboard", "/index.html", "/dashboard.html"):
                try:
                    accept_encoding = self.headers.get("Accept-Encoding", "")
                    use_gzip = "gzip" in accept_encoding
                    payload, is_gzipped = get_dashboard_payload(accept_gzip=use_gzip)
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    if is_gzipped:
                        self.send_header("Content-Encoding", "gzip")
                    self.send_header("Content-Length", str(len(payload)))
                    self.send_header("Cache-Control", "no-cache, must-revalidate")
                    self._set_cors_headers()
                    self.end_headers()
                    self.wfile.write(payload)
                    self.wfile.flush()
                    return
                except Exception as ex:
                    print(f"[!] Error serving dashboard.html: {ex}")
                    return super().do_GET()

            elif self.path == "/api/state":
                state = bridge.get_state()
                self._send_json_response(state)
                return

            elif self.path == "/api/health":
                health = {
                    "status": "ONLINE",
                    "service": "CPS Traffic Gateway",
                    "backend_linked": bridge.get_state().get("backend_online", False),
                    "timestamp": time.time()
                }
                self._send_json_response(health)
                return

            elif self.path == "/api/keys/status":
                gm_key = os.environ.get("GOOGLE_MAPS_BROWSER_API_KEY", "").strip() or os.environ.get("GOOGLE_MAPS_SERVER_API_KEY", "").strip()
                tt_key = os.environ.get("TOMTOM_API_KEY", "").strip()

                gm_preview = f"{gm_key[:6]}...{gm_key[-4:]}" if len(gm_key) > 10 else ("Configured" if gm_key else "Not Configured")
                tt_preview = f"{tt_key[:6]}...{tt_key[-4:]}" if len(tt_key) > 10 else ("Configured" if tt_key else "Not Configured")

                self._send_json_response({
                    "google_maps": {
                        "configured": bool(gm_key),
                        "preview": gm_preview,
                        "key": gm_key
                    },
                    "tomtom": {
                        "configured": bool(tt_key),
                        "preview": tt_preview,
                        "key": tt_key
                    }
                })
                return

            elif self.path == "/api/cv/telemetry":
                validator = get_camera_validator()
                telemetry = validator.get_telemetry()
                self._send_json_response(telemetry)
                return

            elif self.path == "/api/cv/export":
                validator = get_camera_validator()
                csv_path, json_path = validator.export_report()
                res = {
                    "success": True,
                    "message": "Real-world camera validation reports generated successfully",
                    "csv_file": csv_path,
                    "json_file": json_path,
                    "timestamp": time.time()
                }
                self._send_json_response(res)
                return

            elif self.path == "/api/fusion/telemetry":
                evaluator = get_fusion_evaluator()
                telemetry = evaluator.get_live_telemetry()
                self._send_json_response(telemetry)
                return

            elif self.path == "/api/fusion/export":
                evaluator = get_fusion_evaluator()
                csv_path, json_path = evaluator.export_results()
                res = {
                    "success": True,
                    "message": "Stage 2 sensor fusion benchmark reports generated successfully",
                    "csv_file": csv_path,
                    "json_file": json_path,
                    "total_scenarios": len(evaluator.evaluation_records),
                    "timestamp": time.time()
                }
                self._send_json_response(res)
                return

            # Stage 8 - AI-Powered Traffic Prediction Engine Endpoints
            elif self.path.startswith("/api/v2/predictions/forecast"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", ["pune"])[0]
                horizon = int(params.get("horizon", [30])[0])
                engine = get_traffic_prediction_engine()
                if params.get("all_horizons", ["false"])[0].lower() == "true":
                    res = engine.predict_all_horizons(city_id)
                else:
                    res = engine.predict_city_traffic(city_id, horizon_minutes=horizon)
                self._send_json_response(res)
                return

            elif self.path.startswith("/api/v2/predictions/evaluation"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", ["pune"])[0]
                engine = get_traffic_prediction_engine()
                res = engine.evaluate_predictions(city_id)
                self._send_json_response(res)
                return

            elif self.path == "/api/v2/predictions/models":
                engine = get_traffic_prediction_engine()
                models = engine.list_models()
                self._send_json_response({
                    "success": True,
                    "models": models,
                    "total": len(models),
                    "timestamp": time.time()
                })
                return

            elif self.path.startswith("/api/v2/predictions/timing-adjustment"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", ["pune"])[0]
                horizon = int(params.get("horizon", [15])[0])
                engine = get_traffic_prediction_engine()
                res = engine.get_signal_timing_adjustment(city_id, horizon_minutes=horizon)
                self._send_json_response(res)
                return

            # Stage 9 - AI Traffic Problem Detection & Recommendation Engine Endpoints
            elif self.path.startswith("/api/v2/problems/active"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", [None])[0]
                severity = params.get("severity", [None])[0]
                detector = get_traffic_problem_detector()
                problems = detector.list_active_problems(city_id=city_id, severity=severity)
                self._send_json_response({
                    "success": True,
                    "count": len(problems),
                    "problems": problems,
                    "timestamp": time.time()
                })
                return

            elif self.path.startswith("/api/v2/problems/history"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", [None])[0]
                detector = get_traffic_problem_detector()
                if detector.db:
                    history = detector.db.get_traffic_problems(city_id=city_id, limit=50)
                else:
                    history = []
                self._send_json_response({
                    "success": True,
                    "count": len(history),
                    "problems": history,
                    "timestamp": time.time()
                })
                return

            elif self.path.startswith("/api/v2/recommendations/active"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                status = params.get("status", [None])[0]
                detector = get_traffic_problem_detector()
                recs = detector.list_active_recommendations(status=status)
                self._send_json_response({
                    "success": True,
                    "count": len(recs),
                    "recommendations": recs,
                    "timestamp": time.time()
                })
                return

            elif self.path.startswith("/api/v2/recommendations/explain"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                rec_id = params.get("recommendation_id", [""])[0]
                detector = get_traffic_problem_detector()
                res = detector.explain_recommendation_by_id(rec_id)
                self._send_json_response(res)
                return

            # Stage 10 - What-If Scenario Simulator Endpoints
            elif self.path == "/api/v2/simulator/scenarios":
                sim = get_what_if_simulator()
                scenarios = sim.get_preset_scenarios()
                self._send_json_response({
                    "success": True,
                    "scenarios": scenarios,
                    "count": len(scenarios),
                    "timestamp": time.time()
                })
                return

            elif self.path.startswith("/api/v2/simulator/experiments"):
                sim = get_what_if_simulator()
                experiments = sim.list_experiments()
                self._send_json_response({
                    "success": True,
                    "experiments": experiments,
                    "count": len(experiments),
                    "timestamp": time.time()
                })
                return

            elif self.path.startswith("/api/v2/simulator/experiment-detail"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                exp_id = params.get("experiment_id", [""])[0]
                sim = get_what_if_simulator()
                res = sim.get_experiment_details(exp_id)
                self._send_json_response(res)
                return

            # Stage 11 - City-Level Traffic Digital Twin Endpoints
            elif self.path.startswith("/api/v2/twin/network"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", ["pune"])[0]
                twin = get_digital_twin_engine()
                res = twin.get_city_network(city_id)
                self._send_json_response(res)
                return

            elif self.path.startswith("/api/v2/twin/sync"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", ["pune"])[0]
                twin = get_digital_twin_engine()
                # Grab live simulation bridge state for real-time intersection sync
                cps_state = bridge.get_state()
                live_signals = {
                    f"{city_id}_univ_circle": {
                        "current_phase": cps_state.get("current_phase"),
                        "cycle_duration_sec": 60.0,
                        "approach_queues": {
                            "app_1": cps_state.get("north_queue", 10),
                            "app_2": cps_state.get("south_queue", 8)
                        }
                    }
                }
                res = twin.sync_network_state(city_id, live_signal_states=live_signals)
                self._send_json_response(res)
                return

            elif self.path.startswith("/api/v2/twin/replay"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", ["pune"])[0]
                limit = int(params.get("limit", [60])[0])
                twin = get_digital_twin_engine()
                res = twin.get_replay_timeline(city_id, limit=limit)
                self._send_json_response(res)
                return

            # Stage 12 - AI Cybersecurity & CPS Resilience Endpoints
            elif self.path == "/api/v2/security/status":
                sec = get_cps_cybersecurity_engine()
                res = sec.get_security_status()
                self._send_json_response(res)
                return

            elif self.path.startswith("/api/v2/security/events"):
                sec = get_cps_cybersecurity_engine()
                events = sec.list_security_events()
                self._send_json_response({
                    "success": True,
                    "count": len(events),
                    "events": events,
                    "timestamp": time.time()
                })
                return

            # Stage 7.3 - India-Wide Traffic Intelligence Map Endpoints
            elif self.path == "/api/v2/india/config":
                svc = get_india_traffic_service()
                self._send_json_response(svc.get_map_config())
                return

            elif self.path == "/api/v2/india/cities":
                svc = get_india_traffic_service()
                cities = svc.get_cities_summary()
                self._send_json_response({
                    "success": True,
                    "count": len(cities),
                    "cities": cities,
                    "timestamp": time.time()
                })
                return

            elif self.path == "/api/v2/india/highways":
                svc = get_india_traffic_service()
                self._send_json_response(svc.get_highways_geojson())
                return

            elif self.path.startswith("/api/v2/india/intersections"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", [None])[0]
                svc = get_india_traffic_service()
                self._send_json_response(svc.get_intersections_geojson(city_id=city_id))
                return

            elif self.path.startswith("/api/v2/india/intersection-detail"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                inter_id = params.get("intersection_id", [""])[0]
                svc = get_india_traffic_service()
                detail = svc.get_intersection_detail(inter_id)
                if detail:
                    self._send_json_response({"success": True, "data": detail})
                else:
                    self._send_json_response({"error": "Intersection not found"}, status_code=404)
                return

            elif self.path.startswith("/api/v2/india/heatmap"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", [None])[0]
                svc = get_india_traffic_service()
                self._send_json_response(svc.get_congestion_heatmap(city_id=city_id))
                return

            elif self.path.startswith("/api/v2/india/incidents"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", [None])[0]
                svc = get_india_traffic_service()
                self._send_json_response(svc.get_incidents_geojson(city_id=city_id))
                return

            elif self.path.startswith("/api/v2/india/predictions"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", [None])[0]
                horizon = int(params.get("horizon", [30])[0])
                svc = get_india_traffic_service()
                self._send_json_response(svc.get_ai_predictions_geojson(city_id=city_id, horizon_minutes=horizon))
                return

            # Stage 7.2 - Multi-City Traffic Intelligence Endpoints
            elif self.path.startswith("/api/city/multicity/cities"):
                mgr = get_multi_city_manager()
                overview = mgr.get_multi_city_overview()
                self._send_json_response({
                    "cities": overview,
                    "total": len(overview),
                    "timestamp": time.time()
                })
                return

            elif self.path.startswith("/api/city/multicity/summary"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", ["pune"])[0]
                mgr = get_multi_city_manager()
                summary = mgr.get_city_traffic_summary(city_id)
                self._send_json_response(summary)
                return

            elif self.path.startswith("/api/city/multicity/analytics"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", ["pune"])[0]
                engine = DailyAnalyticsEngine()
                analytics = engine.compute_city_daily_analytics(city_id)
                self._send_json_response(analytics)
                return

            elif self.path.startswith("/api/city/multicity/incidents"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                city_id = params.get("city_id", ["pune"])[0]
                mgr = get_multi_city_manager()
                incidents = mgr.database.get_active_incidents(city_id)
                self._send_json_response({
                    "city_id": city_id,
                    "count": len(incidents),
                    "incidents": incidents,
                    "timestamp": time.time()
                })
                return

            # Stage 7 - Real-World City Traffic Intelligence Endpoints
            elif self.path == "/api/city/config":
                maps_client = get_google_maps_client()
                self._send_json_response(maps_client.get_public_config())
                return

            elif self.path == "/api/city/intersections":
                mgr = get_intersection_manager()
                self._send_json_response({
                    "intersections": mgr.list_intersections_dict(),
                    "total": len(mgr.list_intersections_dict())
                })
                return

            elif self.path.startswith("/api/city/search"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                q = params.get("q", [""])[0]
                places_svc = get_places_service()
                matches = places_svc.search_locations(q)
                self._send_json_response({
                    "query": q,
                    "predictions": matches,
                    "count": len(matches)
                })
                return

            elif self.path.startswith("/api/city/signal"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                inter_id = params.get("intersection_id", ["pune_univ_circle"])[0]
                sig_provider = get_signal_state_provider()
                state = sig_provider.get_signal_state(inter_id)
                self._send_json_response(state)
                return

            elif self.path.startswith("/api/city/analyze"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                inter_id = params.get("intersection_id", ["pune_univ_circle"])[0]
                mgr = get_intersection_manager()
                inter = mgr.get_intersection(inter_id)
                if not inter:
                    self._send_json_response({"error": f"Intersection '{inter_id}' not found"}, status_code=404)
                    return

                analyzer = get_approach_analyzer()
                engine = TrafficIntelligenceEngine()
                analysis = analyzer.analyze_intersection(inter)
                cps_state = bridge.get_state()
                recs = engine.calculate_recommendations(analysis["approaches"], cps_simulated_state=cps_state)

                payload = {
                    "intersection": inter.to_dict(),
                    "analysis": analysis,
                    "recommendations": recs,
                    "timestamp": time.time()
                }
                self._send_json_response(payload)
                return

            elif self.path.startswith("/api/city/export"):
                parsed = urllib.parse.urlparse(self.path)
                params = urllib.parse.parse_qs(parsed.query)
                inter_id = params.get("intersection_id", ["pune_univ_circle"])[0]
                mgr = get_intersection_manager()
                inter = mgr.get_intersection(inter_id) or mgr.list_intersections()[0]
                analyzer = get_approach_analyzer()
                engine = TrafficIntelligenceEngine()
                analysis = analyzer.analyze_intersection(inter)
                recs = engine.calculate_recommendations(analysis["approaches"])

                filename = f"city_traffic_{inter.intersection_id}_{int(time.time())}.csv"
                filepath = os.path.join(DIRECTORY, filename)
                try:
                    with open(filepath, "w", encoding="utf-8") as f:
                        f.write("Intersection_ID,Intersection_Name,City,Direction,Road_Name,Distance_M,Static_Duration_S,Traffic_Duration_S,Delay_Seconds,Delay_Percentage,Congestion_Tier,Recommended_Green_S,Pedestrian_Walk_S\n")
                        splits = recs.get("recommended_splits", {})
                        for app in analysis.get("approaches", []):
                            app_id = app.get("approach_id", "")
                            split = splits.get(app_id, {})
                            f.write(
                                f"{inter.intersection_id},{inter.name},{inter.city},"
                                f"{app.get('direction_name', '')},{app.get('road_name', '')},"
                                f"{app.get('distance_meters', 0)},{app.get('static_duration_sec', 0)},"
                                f"{app.get('traffic_duration_sec', 0)},{app.get('delay_seconds', 0)},"
                                f"{app.get('delay_percentage', 0)},{app.get('congestion_category', 'LOW')},"
                                f"{split.get('green_s', 5.0)},{split.get('pedestrian_walk_s', 0.0)}\n"
                            )
                    self._send_json_response({
                        "success": True,
                        "csv_file": filename,
                        "filepath": filepath,
                        "intersection_id": inter.intersection_id,
                        "timestamp": time.time()
                    })
                except Exception as ex:
                    self._send_json_response({"error": str(ex)}, status_code=500)
                return

            return super().do_GET()
        except Exception as e:
            print(f"[!] Exception in do_GET: {e}")
            self._send_json_response({"error": str(e)}, status_code=500)

    def do_POST(self):
        bridge = get_simulation_bridge()

        if self.path == "/api/keys/save":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                gm_key = data.get("google_maps_key", "").strip()
                tt_key = data.get("tomtom_key", "").strip()

                updates = {}
                if "google_maps_key" in data:
                    updates["GOOGLE_MAPS_BROWSER_API_KEY"] = gm_key
                    updates["GOOGLE_MAPS_SERVER_API_KEY"] = gm_key
                if "tomtom_key" in data:
                    updates["TOMTOM_API_KEY"] = tt_key

                update_env_file(updates)

                # Dynamically reconfigure live singletons in memory
                import stage7_city_intelligence.google_maps_client as gmc
                gmc._client_instance = gmc.GoogleMapsClient(server_api_key=gm_key, browser_api_key=gm_key)

                import stage7_city_intelligence.multi_city_manager as mcm
                import stage7_city_intelligence.tomtom_client as ttc
                mcm._manager_instance = mcm.MultiCityManager(tomtom_client=ttc.TomTomClient(api_key=tt_key))

                self._send_json_response({
                    "success": True,
                    "message": "API keys saved to .env and activated across live traffic intelligence engines!",
                    "google_maps_active": bool(gm_key),
                    "tomtom_active": bool(tt_key)
                })
            except Exception as ex:
                self._send_json_response({"success": False, "error": str(ex)}, status_code=500)
            return

        elif self.path == "/api/keys/reset":
            try:
                update_env_file({
                    "GOOGLE_MAPS_BROWSER_API_KEY": "",
                    "GOOGLE_MAPS_SERVER_API_KEY": "",
                    "TOMTOM_API_KEY": ""
                })
                import stage7_city_intelligence.google_maps_client as gmc
                gmc._client_instance = gmc.GoogleMapsClient(force_mock=True)

                import stage7_city_intelligence.multi_city_manager as mcm
                import stage7_city_intelligence.tomtom_client as ttc
                mcm._manager_instance = mcm.MultiCityManager(tomtom_client=ttc.TomTomClient(force_mock=True))

                self._send_json_response({
                    "success": True,
                    "message": "Keys cleared. Switched cleanly to offline simulation mock engine."
                })
            except Exception as ex:
                self._send_json_response({"success": False, "error": str(ex)}, status_code=500)
            return

        elif self.path == "/api/control":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8"))
                action = data.get("action")
                params = data.get("params", {})
                bridge.queue_command(action, params)

                response = {
                    "success": True,
                    "action": action,
                    "queued_at": time.time(),
                    "message": f"Command '{action}' successfully queued."
                }
                status_code = 200
            except Exception as e:
                response = {
                    "success": False,
                    "error": str(e)
                }
                status_code = 400

            self._send_json_response(response, status_code=status_code)
            return

        elif self.path == "/api/city/multicity/purge-cache":
            try:
                mgr = get_multi_city_manager()
                res = mgr.purge_cache_and_stale_data()
                self._send_json_response({
                    "success": True,
                    "message": "Operational client cache and stale database observations successfully purged.",
                    "details": res,
                    "timestamp": time.time()
                })
            except Exception as ex:
                self._send_json_response({"success": False, "error": str(ex)}, status_code=500)
            return

        elif self.path == "/api/cv/validate":
            validator = get_camera_validator()
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                action = data.get("action", "start")
                source = data.get("source", 0)

                if action == "start":
                    ok = validator.start(source=source)
                    response = {"success": ok, "status": validator.status, "source": source}
                elif action == "stop":
                    validator.stop()
                    response = {"success": True, "status": validator.status}
                elif action == "pause":
                    validator.pause()
                    response = {"success": True, "status": validator.status}
                elif action == "resume":
                    validator.resume()
                    response = {"success": True, "status": validator.status}
                elif action == "load_ground_truth":
                    gt = data.get("ground_truth", {})
                    ok = validator.load_ground_truth(gt)
                    response = {"success": ok, "status": validator.status}
                elif action == "export":
                    csv_p, json_p = validator.export_report()
                    response = {"success": True, "csv_file": csv_p, "json_file": json_p}
                else:
                    response = {"success": False, "error": f"Unknown action '{action}'"}

                status_code = 200
            except Exception as e:
                response = {"success": False, "error": str(e)}
                status_code = 400

            self._send_json_response(response, status_code=status_code)
            return

        # Stage 7 POST Endpoints
        elif self.path == "/api/city/search":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                query = data.get("query", "")
                places_svc = get_places_service()
                matches = places_svc.search_locations(query)
                self._send_json_response({"query": query, "predictions": matches, "count": len(matches)})
            except Exception as e:
                self._send_json_response({"error": str(e)}, status_code=400)
            return

        elif self.path == "/api/city/intersection":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                action = data.get("action", "select")
                mgr = get_intersection_manager()

                if action == "register":
                    validated = CityDataValidator.validate_intersection_dict(data.get("intersection", {}))
                    inter = mgr.register_intersection(validated)
                    self._send_json_response({"success": True, "intersection": inter.to_dict()})
                else:
                    inter_id = data.get("intersection_id", "pune_univ_circle")
                    inter = mgr.get_intersection(inter_id)
                    if not inter:
                        self._send_json_response({"error": f"Intersection '{inter_id}' not found"}, status_code=404)
                    else:
                        self._send_json_response({"success": True, "intersection": inter.to_dict()})
            except Exception as e:
                self._send_json_response({"error": str(e)}, status_code=400)
            return

        elif self.path == "/api/city/analyze":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                inter_id = data.get("intersection_id", "pune_univ_circle")
                emergency_app = data.get("emergency_approach_id")
                sim_delays = data.get("simulated_delays")

                mgr = get_intersection_manager()
                inter = mgr.get_intersection(inter_id)
                if not inter:
                    self._send_json_response({"error": f"Intersection '{inter_id}' not found"}, status_code=404)
                    return

                analyzer = get_approach_analyzer()
                engine = TrafficIntelligenceEngine()
                analysis = analyzer.analyze_intersection(inter, simulated_delays=sim_delays)
                cps_state = bridge.get_state()
                recs = engine.calculate_recommendations(
                    analysis["approaches"],
                    emergency_approach_id=emergency_app,
                    cps_simulated_state=cps_state
                )

                self._send_json_response({
                    "success": True,
                    "intersection": inter.to_dict(),
                    "analysis": analysis,
                    "recommendations": recs,
                    "timestamp": time.time()
                })
            except Exception as e:
                self._send_json_response({"error": str(e)}, status_code=400)
            return

        elif self.path == "/api/v2/recommendations/act":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                rec_id = data.get("recommendation_id", "")
                action = data.get("action", "APPROVE")
                notes = data.get("operator_notes", "")
                detector = get_traffic_problem_detector()
                res = detector.act_on_recommendation(rec_id, action, operator_notes=notes)
                status_code = 200 if res.get("success") else 400
                self._send_json_response(res, status_code=status_code)
            except Exception as ex:
                self._send_json_response({"error": str(ex)}, status_code=500)
            return

        elif self.path == "/api/v2/problems/diagnose":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                telemetry = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                detector = get_traffic_problem_detector()
                res = detector.analyze_intersection_telemetry(telemetry)
                self._send_json_response(res)
            except Exception as ex:
                self._send_json_response({"error": str(ex)}, status_code=500)
            return

        elif self.path == "/api/v2/simulator/run":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                sim = get_what_if_simulator()
                scenario_params = data.get("scenario_params", {})
                algorithms = data.get("algorithms")
                res = sim.run_experiment(scenario_params, algorithms=algorithms)
                self._send_json_response(res)
            except Exception as ex:
                self._send_json_response({"error": str(ex)}, status_code=500)
            return

        elif self.path == "/api/v2/twin/snapshot":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                city_id = data.get("city_id", "pune")
                incidents = data.get("active_incidents", [])
                twin = get_digital_twin_engine()
                res = twin.capture_snapshot(city_id, active_incidents=incidents)
                self._send_json_response({"success": True, "snapshot": res})
            except Exception as ex:
                self._send_json_response({"error": str(ex)}, status_code=500)
            return

        elif self.path == "/api/v2/security/simulate-attack":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                atk_type = data.get("attack_type", "SENSOR_SPOOFING")
                target = data.get("target", "north_approach")
                sec = get_cps_cybersecurity_engine()
                res = sec.simulate_attack(atk_type, target=target)
                self._send_json_response(res)
            except Exception as ex:
                self._send_json_response({"error": str(ex)}, status_code=500)
            return

        elif self.path == "/api/v2/security/quarantine/release":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            try:
                data = json.loads(post_body.decode("utf-8")) if content_len > 0 else {}
                sensor_id = data.get("sensor_id", "")
                sec = get_cps_cybersecurity_engine()
                released = sec.resilience.release_sensor(sensor_id)
                self._send_json_response({"success": released, "sensor_id": sensor_id})
            except Exception as ex:
                self._send_json_response({"error": str(ex)}, status_code=500)
            return

        self.send_response(404)
        self.end_headers()


def open_browser(port):
    url = f"http://127.0.0.1:{port}/dashboard.html"
    health_url = f"http://127.0.0.1:{port}/api/health"
    # Ensure server is fully accepting connections before opening browser
    for _ in range(40):
        try:
            with urllib.request.urlopen(health_url, timeout=0.4) as resp:
                if resp.getcode() == 200:
                    break
        except Exception:
            time.sleep(0.1)

    print(f"\n[+] Gateway is verified active! Opening Dashboard at: {url}", flush=True)
    try:
        os.startfile(url)
    except Exception:
        webbrowser.open(url)


def main():
    global PORT
    print("=" * 70)
    print("  SMART TRAFFIC SIGNAL CONTROL SYSTEM -- CPS TELEMETRY GATEWAY")
    print("  Student: Mujjamil Hajju")
    print("=" * 70)

    import sys
    if sys.platform != "win32":
        socketserver.TCPServer.allow_reuse_address = True
    else:
        socketserver.TCPServer.allow_reuse_address = False
    candidate_ports = [8050, 8055, 8080, 8090]
    httpd = None

    for port in candidate_ports:
        try:
            httpd = socketserver.ThreadingTCPServer(("0.0.0.0", port), EnterpriseGatewayHandler)
            PORT = port
            break
        except OSError:
            continue

    if httpd is None:
        print("[!] Error: Ports 8050, 8055, 8080 are currently in use.")
        return

    # Start browser in background thread
    threading.Thread(target=open_browser, args=(PORT,), daemon=True).start()

    print(f"\n[+] Gateway server active on http://127.0.0.1:{PORT}/")
    print("[+] Endpoints:")
    print(f"    - Web Dashboard : http://127.0.0.1:{PORT}/dashboard.html")
    print(f"    - Telemetry API : http://127.0.0.1:{PORT}/api/state")
    print(f"    - Control API   : http://127.0.0.1:{PORT}/api/control")
    print(f"    - Health Check  : http://127.0.0.1:{PORT}/api/health")
    print("[*] Press Ctrl+C to terminate.")

    with httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[-] Shutting down gateway server. Goodbye!")


if __name__ == "__main__":
    main()
