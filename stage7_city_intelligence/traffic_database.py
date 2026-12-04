"""
stage7_city_intelligence/traffic_database.py
--------------------------------------------
Persistence engine for Multi-City Traffic Intelligence.

Implements the 10-table schema supporting:
  1. cities
  2. road_segments
  3. intersections
  4. traffic_observations
  5. traffic_incidents
  6. camera_observations
  7. sensor_observations
  8. signal_telemetry
  9. traffic_daily_summaries
  10. provider_health

Built using Python's standard library sqlite3 for zero-dependency local operation,
with schema compatibility for PostgreSQL / PostGIS.
Includes data purging routines to clean stale cache/historical records.
"""

import os
import sqlite3
import time
import json
import logging
from typing import Dict, List, Optional, Any, Tuple

logger = logging.getLogger("TrafficDatabase")

DEFAULT_DB_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "traffic_intelligence.db")


class TrafficDatabase:
    """
    Thread-safe SQLite database manager for traffic intelligence records.
    """

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or DEFAULT_DB_FILE
        self._init_schema()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        # Enable WAL mode, memory temp store, and 256MB mmap for high-performance concurrent read/writes
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA temp_store=MEMORY;")
            conn.execute("PRAGMA mmap_size=268435456;")
            conn.execute("PRAGMA cache_size=-64000;")
        except Exception:
            pass
        return conn

    def _init_schema(self) -> None:
        """Initializes all 10 schema tables and associated indexes if not present."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()

            # 1. cities
            cur.execute("""
            CREATE TABLE IF NOT EXISTS cities (
                city_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                state TEXT NOT NULL,
                country TEXT NOT NULL,
                center_lat REAL NOT NULL,
                center_lon REAL NOT NULL,
                bbox_min_lat REAL NOT NULL,
                bbox_min_lon REAL NOT NULL,
                bbox_max_lat REAL NOT NULL,
                bbox_max_lon REAL NOT NULL,
                collection_interval_seconds INTEGER DEFAULT 120,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            );
            """)

            # 2. road_segments
            cur.execute("""
            CREATE TABLE IF NOT EXISTS road_segments (
                segment_id TEXT PRIMARY KEY,
                city_id TEXT NOT NULL,
                name TEXT NOT NULL,
                road_type TEXT DEFAULT 'arterial',
                speed_limit_kmh REAL DEFAULT 50.0,
                start_lat REAL NOT NULL,
                start_lon REAL NOT NULL,
                end_lat REAL NOT NULL,
                end_lon REAL NOT NULL,
                created_at REAL NOT NULL,
                FOREIGN KEY (city_id) REFERENCES cities (city_id) ON DELETE CASCADE
            );
            """)

            # 3. intersections
            cur.execute("""
            CREATE TABLE IF NOT EXISTS intersections (
                intersection_id TEXT PRIMARY KEY,
                city_id TEXT NOT NULL,
                name TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                approach_count INTEGER DEFAULT 4,
                created_at REAL NOT NULL,
                FOREIGN KEY (city_id) REFERENCES cities (city_id) ON DELETE CASCADE
            );
            """)

            # 4. traffic_observations
            cur.execute("""
            CREATE TABLE IF NOT EXISTS traffic_observations (
                observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                segment_id TEXT NOT NULL,
                city_id TEXT NOT NULL,
                provider TEXT NOT NULL,
                current_speed_kmh REAL NOT NULL,
                free_flow_speed_kmh REAL NOT NULL,
                travel_time_sec REAL NOT NULL,
                delay_percentage REAL NOT NULL,
                congestion_level TEXT NOT NULL,
                confidence REAL NOT NULL,
                timestamp REAL NOT NULL,
                FOREIGN KEY (segment_id) REFERENCES road_segments (segment_id) ON DELETE CASCADE
            );
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_traffic_obs_city_time ON traffic_observations (city_id, timestamp);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_traffic_obs_seg_time ON traffic_observations (segment_id, timestamp);")

            # 5. traffic_incidents
            cur.execute("""
            CREATE TABLE IF NOT EXISTS traffic_incidents (
                incident_id TEXT PRIMARY KEY,
                city_id TEXT NOT NULL,
                provider TEXT NOT NULL,
                category TEXT NOT NULL,
                severity TEXT NOT NULL,
                description TEXT,
                delay_seconds INTEGER DEFAULT 0,
                length_meters INTEGER DEFAULT 0,
                road_name TEXT,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                is_resolved INTEGER DEFAULT 0,
                detected_at REAL NOT NULL,
                resolved_at REAL,
                FOREIGN KEY (city_id) REFERENCES cities (city_id) ON DELETE CASCADE
            );
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_incidents_city ON traffic_incidents (city_id, is_resolved);")

            # 6. camera_observations
            cur.execute("""
            CREATE TABLE IF NOT EXISTS camera_observations (
                observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                intersection_id TEXT NOT NULL,
                approach_direction TEXT NOT NULL,
                vehicle_count INTEGER NOT NULL,
                fps REAL NOT NULL,
                f1_score REAL DEFAULT 0.0,
                timestamp REAL NOT NULL
            );
            """)

            # 7. sensor_observations
            cur.execute("""
            CREATE TABLE IF NOT EXISTS sensor_observations (
                observation_id INTEGER PRIMARY KEY AUTOINCREMENT,
                intersection_id TEXT NOT NULL,
                approach_direction TEXT NOT NULL,
                fused_count REAL NOT NULL,
                confidence_score REAL NOT NULL,
                confidence_level TEXT NOT NULL,
                timestamp REAL NOT NULL
            );
            """)

            # 8. signal_telemetry
            cur.execute("""
            CREATE TABLE IF NOT EXISTS signal_telemetry (
                telemetry_id INTEGER PRIMARY KEY AUTOINCREMENT,
                intersection_id TEXT NOT NULL,
                active_phase TEXT NOT NULL,
                green_elapsed REAL NOT NULL,
                cycle_count INTEGER NOT NULL,
                emergency_preemption INTEGER DEFAULT 0,
                pedestrian_active INTEGER DEFAULT 0,
                timestamp REAL NOT NULL
            );
            """)

            # 9. traffic_daily_summaries
            cur.execute("""
            CREATE TABLE IF NOT EXISTS traffic_daily_summaries (
                summary_id INTEGER PRIMARY KEY AUTOINCREMENT,
                city_id TEXT NOT NULL,
                summary_date TEXT NOT NULL,
                avg_speed_kmh REAL NOT NULL,
                median_speed_kmh REAL NOT NULL,
                avg_delay_pct REAL NOT NULL,
                peak_morning_hour INTEGER,
                peak_evening_hour INTEGER,
                total_incidents INTEGER DEFAULT 0,
                created_at REAL NOT NULL,
                UNIQUE (city_id, summary_date)
            );
            """)

            # 10. provider_health
            cur.execute("""
            CREATE TABLE IF NOT EXISTS provider_health (
                health_id INTEGER PRIMARY KEY AUTOINCREMENT,
                provider TEXT NOT NULL,
                endpoint TEXT NOT NULL,
                status_code INTEGER NOT NULL,
                latency_ms REAL NOT NULL,
                is_available INTEGER NOT NULL,
                timestamp REAL NOT NULL
            );
            """)

            # 11. Stage 8: traffic_predictions
            cur.execute("""
            CREATE TABLE IF NOT EXISTS traffic_predictions (
                prediction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                city_id TEXT NOT NULL,
                intersection_id TEXT NOT NULL,
                corridor_name TEXT,
                horizon_minutes INTEGER NOT NULL,
                predicted_volume REAL NOT NULL,
                predicted_speed_kmh REAL NOT NULL,
                predicted_queue REAL NOT NULL,
                predicted_wait_sec REAL NOT NULL,
                congestion_probability REAL NOT NULL,
                model_name TEXT NOT NULL,
                model_version TEXT NOT NULL,
                confidence REAL NOT NULL,
                timestamp REAL NOT NULL
            );
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_pred_city_hor ON traffic_predictions (city_id, horizon_minutes, timestamp);")

            # 12. Stage 8: prediction_evaluations
            cur.execute("""
            CREATE TABLE IF NOT EXISTS prediction_evaluations (
                eval_id INTEGER PRIMARY KEY AUTOINCREMENT,
                prediction_id INTEGER,
                city_id TEXT NOT NULL,
                horizon_minutes INTEGER NOT NULL,
                actual_speed_kmh REAL NOT NULL,
                predicted_speed_kmh REAL NOT NULL,
                mae REAL NOT NULL,
                rmse REAL NOT NULL,
                mape REAL NOT NULL,
                evaluated_at REAL NOT NULL
            );
            """)

            # 13. Stage 8: ml_model_registry
            cur.execute("""
            CREATE TABLE IF NOT EXISTS ml_model_registry (
                model_id TEXT PRIMARY KEY,
                model_name TEXT NOT NULL,
                model_type TEXT NOT NULL,
                version TEXT NOT NULL,
                horizon_minutes INTEGER NOT NULL,
                metrics_json TEXT NOT NULL,
                parameters_json TEXT NOT NULL,
                trained_at REAL NOT NULL,
                is_active INTEGER DEFAULT 1
            );
            """)

            # 14. Stage 9: traffic_problems
            cur.execute("""
            CREATE TABLE IF NOT EXISTS traffic_problems (
                problem_id TEXT PRIMARY KEY,
                city_id TEXT NOT NULL,
                intersection_id TEXT NOT NULL,
                category TEXT NOT NULL,
                severity TEXT NOT NULL,
                status TEXT NOT NULL,
                summary TEXT,
                primary_cause TEXT,
                metrics_json TEXT,
                detected_at REAL NOT NULL,
                resolved_at REAL
            );
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_prob_city_stat ON traffic_problems (city_id, status, detected_at);")

            # 15. Stage 9: traffic_recommendations
            cur.execute("""
            CREATE TABLE IF NOT EXISTS traffic_recommendations (
                recommendation_id TEXT PRIMARY KEY,
                problem_id TEXT NOT NULL,
                category TEXT NOT NULL,
                severity TEXT NOT NULL,
                intersection_id TEXT NOT NULL,
                action_type TEXT NOT NULL,
                recommended_action TEXT NOT NULL,
                expected_impact TEXT NOT NULL,
                parameters_json TEXT,
                confidence REAL NOT NULL,
                status TEXT NOT NULL,
                operator_notes TEXT,
                created_at REAL NOT NULL,
                updated_at REAL
            );
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_rec_status ON traffic_recommendations (status, created_at);")

            # 16. Stage 10: simulation_experiments
            cur.execute("""
            CREATE TABLE IF NOT EXISTS simulation_experiments (
                experiment_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                scenario_type TEXT NOT NULL,
                city_id TEXT NOT NULL,
                intersection_id TEXT NOT NULL,
                duration_seconds INTEGER NOT NULL,
                configuration_json TEXT,
                comparison_json TEXT,
                created_at REAL NOT NULL
            );
            """)

            # 17. Stage 10: simulation_results
            cur.execute("""
            CREATE TABLE IF NOT EXISTS simulation_results (
                result_id INTEGER PRIMARY KEY AUTOINCREMENT,
                experiment_id TEXT NOT NULL,
                algorithm_name TEXT NOT NULL,
                avg_wait_sec REAL NOT NULL,
                max_wait_sec REAL NOT NULL,
                avg_queue_veh REAL NOT NULL,
                max_queue_veh INTEGER NOT NULL,
                throughput_vph REAL NOT NULL,
                fuel_liters REAL NOT NULL,
                emissions_kg_co2 REAL NOT NULL,
                metrics_json TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_sim_exp ON simulation_results (experiment_id, algorithm_name);")

            # 18. Stage 11: digital_twin_snapshots
            cur.execute("""
            CREATE TABLE IF NOT EXISTS digital_twin_snapshots (
                snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                city_id TEXT NOT NULL,
                timestamp REAL NOT NULL,
                overall_health_score REAL NOT NULL,
                nodes_count INTEGER NOT NULL,
                edges_count INTEGER NOT NULL,
                network_state_json TEXT NOT NULL,
                active_incidents_json TEXT
            );
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_twin_city_ts ON digital_twin_snapshots (city_id, timestamp);")

            # 19. Stage 12: security_events
            cur.execute("""
            CREATE TABLE IF NOT EXISTS security_events (
                event_id TEXT PRIMARY KEY,
                attack_type TEXT NOT NULL,
                severity TEXT NOT NULL,
                target TEXT NOT NULL,
                evidence TEXT NOT NULL,
                mitigation TEXT NOT NULL,
                mitigated INTEGER DEFAULT 1,
                timestamp REAL NOT NULL
            );
            """)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_sec_type_ts ON security_events (attack_type, timestamp);")

            # 20. Stage 12: security_audit_logs
            cur.execute("""
            CREATE TABLE IF NOT EXISTS security_audit_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id TEXT NOT NULL,
                action_taken TEXT NOT NULL,
                defense_layer TEXT NOT NULL,
                operator_id TEXT,
                timestamp REAL NOT NULL
            );
            """)

            conn.commit()
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # City & Segment Registration
    # -------------------------------------------------------------------------

    def upsert_city(self, city_data: Dict[str, Any]) -> None:
        """Inserts or updates a city record."""
        now = time.time()
        bbox = city_data.get("bounding_box", {})
        center = city_data.get("center_coordinates", {})
        city_id = city_data["city_id"]

        conn = self._get_connection()
        try:
            conn.execute("""
            INSERT INTO cities (
                city_id, name, state, country,
                center_lat, center_lon,
                bbox_min_lat, bbox_min_lon, bbox_max_lat, bbox_max_lon,
                collection_interval_seconds, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(city_id) DO UPDATE SET
                name=excluded.name,
                state=excluded.state,
                country=excluded.country,
                center_lat=excluded.center_lat,
                center_lon=excluded.center_lon,
                bbox_min_lat=excluded.bbox_min_lat,
                bbox_min_lon=excluded.bbox_min_lon,
                bbox_max_lat=excluded.bbox_max_lat,
                bbox_max_lon=excluded.bbox_max_lon,
                collection_interval_seconds=excluded.collection_interval_seconds,
                updated_at=excluded.updated_at;
            """, (
                city_id,
                city_data.get("name", city_id),
                city_data.get("state", "State"),
                city_data.get("country", "India"),
                float(center.get("lat", 0.0)),
                float(center.get("lon", 0.0)),
                float(bbox.get("min_lat", 0.0)),
                float(bbox.get("min_lon", 0.0)),
                float(bbox.get("max_lat", 0.0)),
                float(bbox.get("max_lon", 0.0)),
                int(city_data.get("collection_interval_seconds", 120)),
                now,
                now
            ))
            conn.commit()
        finally:
            conn.close()

    def upsert_segment(self, city_id: str, segment_data: Dict[str, Any]) -> None:
        """Inserts or updates a road segment record."""
        now = time.time()
        coords = segment_data.get("coordinates", {})
        start = coords.get("start", {})
        end = coords.get("end", {})

        conn = self._get_connection()
        try:
            conn.execute("""
            INSERT INTO road_segments (
                segment_id, city_id, name, road_type, speed_limit_kmh,
                start_lat, start_lon, end_lat, end_lon, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(segment_id) DO UPDATE SET
                name=excluded.name,
                road_type=excluded.road_type,
                speed_limit_kmh=excluded.speed_limit_kmh,
                start_lat=excluded.start_lat,
                start_lon=excluded.start_lon,
                end_lat=excluded.end_lat,
                end_lon=excluded.end_lon;
            """, (
                segment_data["segment_id"],
                city_id,
                segment_data.get("name", "Corridor"),
                segment_data.get("road_type", "arterial"),
                float(segment_data.get("speed_limit_kmh", 50.0)),
                float(start.get("lat", 0.0)),
                float(start.get("lon", 0.0)),
                float(end.get("lat", 0.0)),
                float(end.get("lon", 0.0)),
                now
            ))
            conn.commit()
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # Observations & Incidents Ingestion
    # -------------------------------------------------------------------------

    def record_traffic_observation(
        self,
        segment_id: str,
        city_id: str,
        provider: str,
        current_speed_kmh: float,
        free_flow_speed_kmh: float,
        travel_time_sec: float,
        delay_percentage: float,
        congestion_level: str,
        confidence: float,
        timestamp: Optional[float] = None
    ) -> int:
        """Records a new traffic flow observation."""
        ts = timestamp or time.time()
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO traffic_observations (
                segment_id, city_id, provider, current_speed_kmh,
                free_flow_speed_kmh, travel_time_sec, delay_percentage,
                congestion_level, confidence, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                segment_id, city_id, provider, current_speed_kmh,
                free_flow_speed_kmh, travel_time_sec, delay_percentage,
                congestion_level, confidence, ts
            ))
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()

    def upsert_traffic_incident(self, incident: Dict[str, Any], city_id: str, provider: str = "tomtom") -> None:
        """Inserts or updates an active traffic incident."""
        now = time.time()
        conn = self._get_connection()
        try:
            conn.execute("""
            INSERT INTO traffic_incidents (
                incident_id, city_id, provider, category, severity,
                description, delay_seconds, length_meters, road_name,
                latitude, longitude, is_resolved, detected_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            ON CONFLICT(incident_id) DO UPDATE SET
                delay_seconds=excluded.delay_seconds,
                severity=excluded.severity,
                description=excluded.description,
                is_resolved=0;
            """, (
                incident.get("incident_id", f"inc_{int(now)}"),
                city_id,
                provider,
                incident.get("category", "OTHER"),
                incident.get("severity", "UNKNOWN"),
                incident.get("description", ""),
                int(incident.get("delay_seconds", 0)),
                int(incident.get("length_meters", 0)),
                incident.get("road_name", ""),
                float(incident.get("latitude", 0.0)),
                float(incident.get("longitude", 0.0)),
                now
            ))
            conn.commit()
        finally:
            conn.close()

    def record_provider_health(
        self,
        provider: str,
        endpoint: str,
        status_code: int,
        latency_ms: float,
        is_available: bool
    ) -> None:
        """Records health & availability telemetry for a traffic data provider."""
        conn = self._get_connection()
        try:
            conn.execute("""
            INSERT INTO provider_health (provider, endpoint, status_code, latency_ms, is_available, timestamp)
            VALUES (?, ?, ?, ?, ?, ?)
            """, (provider, endpoint, status_code, latency_ms, 1 if is_available else 0, time.time()))
            conn.commit()
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # Stage 8: Prediction Operations
    # -------------------------------------------------------------------------

    def record_traffic_prediction(
        self,
        city_id: str,
        intersection_id: str,
        corridor_name: str,
        horizon_minutes: int,
        predicted_volume: float,
        predicted_speed_kmh: float,
        predicted_queue: float,
        predicted_wait_sec: float,
        congestion_probability: float,
        model_name: str,
        model_version: str,
        confidence: float,
        timestamp: Optional[float] = None
    ) -> int:
        """Records a multi-horizon forecast in traffic_predictions."""
        ts = timestamp or time.time()
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO traffic_predictions (
                city_id, intersection_id, corridor_name, horizon_minutes,
                predicted_volume, predicted_speed_kmh, predicted_queue,
                predicted_wait_sec, congestion_probability, model_name,
                model_version, confidence, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                city_id, intersection_id, corridor_name, horizon_minutes,
                predicted_volume, predicted_speed_kmh, predicted_queue,
                predicted_wait_sec, congestion_probability, model_name,
                model_version, confidence, ts
            ))
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()

    def get_latest_predictions(
        self,
        city_id: str,
        horizon_minutes: Optional[int] = None,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Retrieves recent predictions for a city, optionally filtered by horizon."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            if horizon_minutes is not None:
                cur.execute("""
                SELECT * FROM traffic_predictions
                WHERE city_id = ? AND horizon_minutes = ?
                ORDER BY timestamp DESC
                LIMIT ?
                """, (city_id, horizon_minutes, limit))
            else:
                cur.execute("""
                SELECT * FROM traffic_predictions
                WHERE city_id = ?
                ORDER BY timestamp DESC
                LIMIT ?
                """, (city_id, limit))
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def record_prediction_evaluation(
        self,
        city_id: str,
        horizon_minutes: int,
        actual_speed_kmh: float,
        predicted_speed_kmh: float,
        mae: float,
        rmse: float,
        mape: float,
        prediction_id: Optional[int] = None
    ) -> int:
        """Records ground-truth prediction evaluation metrics."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO prediction_evaluations (
                prediction_id, city_id, horizon_minutes, actual_speed_kmh,
                predicted_speed_kmh, mae, rmse, mape, evaluated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (prediction_id, city_id, horizon_minutes, actual_speed_kmh,
                  predicted_speed_kmh, mae, rmse, mape, time.time()))
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()

    def get_prediction_evaluations(self, city_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieves recent evaluation metrics for a city."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            SELECT * FROM prediction_evaluations
            WHERE city_id = ?
            ORDER BY evaluated_at DESC
            LIMIT ?
            """, (city_id, limit))
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # Stage 9: Traffic Problems & Recommendations Persistence
    # -------------------------------------------------------------------------

    def record_traffic_problem(self, problem: Dict[str, Any]) -> str:
        """Records a detected traffic problem into traffic_problems."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            INSERT OR REPLACE INTO traffic_problems (
                problem_id, city_id, intersection_id, category, severity,
                status, summary, primary_cause, metrics_json, detected_at, resolved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                problem.get("problem_id"),
                problem.get("city_id"),
                problem.get("intersection_id"),
                problem.get("category"),
                problem.get("severity"),
                problem.get("status", "ACTIVE"),
                problem.get("summary", ""),
                problem.get("root_cause", {}).get("primary_cause", ""),
                json.dumps(problem.get("metrics", {})),
                problem.get("detected_at", time.time()),
                problem.get("resolved_at")
            ))
            conn.commit()
            return problem.get("problem_id", "")
        finally:
            conn.close()

    def get_traffic_problems(
        self,
        city_id: Optional[str] = None,
        status: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Retrieves recorded traffic problems with optional filtering."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            query = "SELECT * FROM traffic_problems WHERE 1=1"
            params: List[Any] = []
            if city_id:
                query += " AND city_id = ?"
                params.append(city_id)
            if status:
                query += " AND status = ?"
                params.append(status)
            query += " ORDER BY detected_at DESC LIMIT ?"
            params.append(limit)
            cur.execute(query, tuple(params))
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def record_traffic_recommendation(self, rec: Dict[str, Any]) -> str:
        """Records an AI recommendation into traffic_recommendations."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            INSERT OR REPLACE INTO traffic_recommendations (
                recommendation_id, problem_id, category, severity, intersection_id,
                action_type, recommended_action, expected_impact, parameters_json,
                confidence, status, operator_notes, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                rec.get("recommendation_id"),
                rec.get("problem_id"),
                rec.get("category"),
                rec.get("severity"),
                rec.get("intersection_id"),
                rec.get("action_type"),
                rec.get("recommended_action"),
                rec.get("expected_impact"),
                json.dumps(rec.get("parameters", {})),
                float(rec.get("confidence", 0.85)),
                rec.get("status", "PENDING"),
                rec.get("operator_notes", ""),
                rec.get("created_at", time.time()),
                rec.get("updated_at")
            ))
            conn.commit()
            return rec.get("recommendation_id", "")
        finally:
            conn.close()

    def update_recommendation_status(
        self,
        recommendation_id: str,
        status: str,
        operator_notes: str = ""
    ) -> bool:
        """Updates the status and operator notes of a recommendation."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            UPDATE traffic_recommendations
            SET status = ?, operator_notes = ?, updated_at = ?
            WHERE recommendation_id = ?
            """, (status, operator_notes, time.time(), recommendation_id))
            conn.commit()
            return cur.rowcount > 0
        finally:
            conn.close()

    def get_traffic_recommendations(
        self,
        status: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Retrieves recorded traffic recommendations."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            if status:
                cur.execute("""
                SELECT * FROM traffic_recommendations
                WHERE status = ?
                ORDER BY created_at DESC
                LIMIT ?
                """, (status, limit))
            else:
                cur.execute("""
                SELECT * FROM traffic_recommendations
                ORDER BY created_at DESC
                LIMIT ?
                """, (limit,))
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # Stage 10: What-If Scenario Simulation Experiments Persistence
    # -------------------------------------------------------------------------

    def record_simulation_experiment(self, exp: Dict[str, Any]) -> str:
        """Records an experiment and its per-algorithm results into SQLite."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            exp_id = exp.get("experiment_id", "")
            cur.execute("""
            INSERT OR REPLACE INTO simulation_experiments (
                experiment_id, name, scenario_type, city_id, intersection_id,
                duration_seconds, configuration_json, comparison_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                exp_id,
                exp.get("name", "What-If Experiment"),
                exp.get("scenario_type", "VOLUME_SURGE"),
                exp.get("city_id", "pune"),
                exp.get("intersection_id", "pune_univ_circle"),
                int(exp.get("duration_seconds", 300)),
                json.dumps(exp.get("configuration", {})),
                json.dumps(exp.get("comparison", {})),
                float(exp.get("created_at", time.time()))
            ))

            # Store per-algorithm metrics
            results = exp.get("results", {})
            for algo, res in results.items():
                m = res.get("metrics", {})
                cur.execute("""
                INSERT INTO simulation_results (
                    experiment_id, algorithm_name, avg_wait_sec, max_wait_sec,
                    avg_queue_veh, max_queue_veh, throughput_vph, fuel_liters,
                    emissions_kg_co2, metrics_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    exp_id,
                    algo,
                    float(m.get("average_waiting_time_sec", 0.0)),
                    float(m.get("max_waiting_time_sec", 0.0)),
                    float(m.get("average_queue_length_veh", 0.0)),
                    int(m.get("max_queue_length_veh", 0)),
                    float(m.get("vehicle_throughput_vph", 0.0)),
                    float(m.get("estimated_fuel_consumption_liters", 0.0)),
                    float(m.get("estimated_emissions_kg_co2", 0.0)),
                    json.dumps(m),
                    time.time()
                ))

            conn.commit()
            return exp_id
        finally:
            conn.close()

    def get_simulation_experiments(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieves past simulation experiments."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            SELECT * FROM simulation_experiments
            ORDER BY created_at DESC
            LIMIT ?
            """, (limit,))
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    def get_simulation_results_by_experiment(self, experiment_id: str) -> List[Dict[str, Any]]:
        """Retrieves all per-algorithm metrics for an experiment."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            SELECT * FROM simulation_results
            WHERE experiment_id = ?
            ORDER BY result_id ASC
            """, (experiment_id,))
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # Stage 11: City Digital Twin Snapshots & Timeline Replay Persistence
    # -------------------------------------------------------------------------

    def record_digital_twin_snapshot(self, snapshot: Dict[str, Any]) -> int:
        """Stores a network graph snapshot in digital_twin_snapshots."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            INSERT INTO digital_twin_snapshots (
                city_id, timestamp, overall_health_score, nodes_count,
                edges_count, network_state_json, active_incidents_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                snapshot.get("city_id", "pune"),
                float(snapshot.get("timestamp", time.time())),
                float(snapshot.get("overall_health_score", 100.0)),
                int(snapshot.get("nodes_count", 0)),
                int(snapshot.get("edges_count", 0)),
                json.dumps(snapshot.get("network_state", {})),
                json.dumps(snapshot.get("active_incidents", []))
            ))
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()

    def get_digital_twin_snapshots(
        self,
        city_id: str,
        limit: int = 60
    ) -> List[Dict[str, Any]]:
        """Retrieves timeline snapshots for a city sorted chronologically."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            SELECT * FROM digital_twin_snapshots
            WHERE city_id = ?
            ORDER BY timestamp DESC
            LIMIT ?
            """, (city_id, limit))
            rows = [dict(r) for r in cur.fetchall()]
            # Return in chronological order
            rows.reverse()
            # Parse json fields
            for r in rows:
                if "network_state_json" in r and r["network_state_json"]:
                    try:
                        r["network_state"] = json.loads(r["network_state_json"])
                    except Exception:
                        r["network_state"] = {}
                if "active_incidents_json" in r and r["active_incidents_json"]:
                    try:
                        r["active_incidents"] = json.loads(r["active_incidents_json"])
                    except Exception:
                        r["active_incidents"] = []
            return rows
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # Stage 12: AI Cybersecurity & CPS Attack Audit Logs Persistence
    # -------------------------------------------------------------------------

    def record_security_event(self, event: Dict[str, Any]) -> str:
        """Stores a cyber attack detection / mitigation event."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            ev_id = event.get("event_id", "")
            cur.execute("""
            INSERT OR REPLACE INTO security_events (
                event_id, attack_type, severity, target, evidence,
                mitigation, mitigated, timestamp
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                ev_id,
                event.get("attack_type", "UNKNOWN"),
                event.get("severity", "MEDIUM"),
                event.get("target", "SYSTEM"),
                event.get("evidence", ""),
                event.get("mitigation", "MONITOR"),
                1 if event.get("mitigated", True) else 0,
                float(event.get("timestamp", time.time()))
            ))
            conn.commit()
            return ev_id
        finally:
            conn.close()

    def get_security_events(
        self,
        attack_type: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """Retrieves recent security attack logs."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            if attack_type:
                cur.execute("""
                SELECT * FROM security_events
                WHERE attack_type = ?
                ORDER BY timestamp DESC
                LIMIT ?
                """, (attack_type, limit))
            else:
                cur.execute("""
                SELECT * FROM security_events
                ORDER BY timestamp DESC
                LIMIT ?
                """, (limit,))
            return [dict(r) for r in cur.fetchall()]
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # Queries & Analytics Retrieval
    # -------------------------------------------------------------------------

    def get_latest_observations(self, city_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Retrieves latest traffic observations for a given city."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            SELECT o.*, s.name as segment_name, s.speed_limit_kmh
            FROM traffic_observations o
            LEFT JOIN road_segments s ON o.segment_id = s.segment_id
            WHERE o.city_id = ?
            ORDER BY o.timestamp DESC
            LIMIT ?
            """, (city_id, limit))
            return [dict(row) for row in cur.fetchall()]
        finally:
            conn.close()

    def get_active_incidents(self, city_id: str) -> List[Dict[str, Any]]:
        """Retrieves unresolved traffic incidents for a given city."""
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            SELECT * FROM traffic_incidents
            WHERE city_id = ? AND is_resolved = 0
            ORDER BY delay_seconds DESC, detected_at DESC
            """, (city_id,))
            return [dict(row) for row in cur.fetchall()]
        finally:
            conn.close()

    def get_provider_health_summary(self, hours: float = 1.0) -> List[Dict[str, Any]]:
        """Retrieves aggregated provider availability and average latency over the recent window."""
        since_t = time.time() - (hours * 3600.0)
        conn = self._get_connection()
        try:
            cur = conn.cursor()
            cur.execute("""
            SELECT provider,
                   COUNT(*) as total_requests,
                   AVG(latency_ms) as avg_latency_ms,
                   SUM(is_available) * 100.0 / COUNT(*) as availability_pct
            FROM provider_health
            WHERE timestamp >= ?
            GROUP BY provider
            """, (since_t,))
            return [dict(row) for row in cur.fetchall()]
        finally:
            conn.close()

    # -------------------------------------------------------------------------
    # Cache & Stale Data Purging (Cleaning Consequences)
    # -------------------------------------------------------------------------

    def purge_old_data(self, observations_retention_days: int = 14, resolved_incidents_hours: int = 24) -> Dict[str, int]:
        """
        Removes expired observations and resolved incidents to keep database lightweight.
        Returns counts of purged rows.
        """
        now = time.time()
        obs_cutoff = now - (observations_retention_days * 86400.0)
        inc_cutoff = now - (resolved_incidents_hours * 3600.0)

        purged_counts = {"observations": 0, "incidents": 0, "health": 0}

        conn = self._get_connection()
        try:
            cur = conn.cursor()

            cur.execute("DELETE FROM traffic_observations WHERE timestamp < ?", (obs_cutoff,))
            purged_counts["observations"] = cur.rowcount

            cur.execute("DELETE FROM traffic_incidents WHERE is_resolved = 1 AND resolved_at < ?", (inc_cutoff,))
            purged_counts["incidents"] = cur.rowcount

            # Keep health metrics for 7 days
            health_cutoff = now - (7 * 86400.0)
            cur.execute("DELETE FROM provider_health WHERE timestamp < ?", (health_cutoff,))
            purged_counts["health"] = cur.rowcount

            conn.commit()
        finally:
            conn.close()

        return purged_counts


# Global database singleton
_db_instance: Optional[TrafficDatabase] = None


def get_traffic_database(db_path: Optional[str] = None) -> TrafficDatabase:
    """Returns or initializes the global TrafficDatabase singleton."""
    global _db_instance
    if _db_instance is None or db_path is not None:
        _db_instance = TrafficDatabase(db_path=db_path)
    return _db_instance
