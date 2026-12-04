# STAGES 8–12 ADVANCED INTELLIGENCE SUBSYSTEMS ARCHITECTURAL AUDIT & IMPLEMENTATION PLAN
## AI-Based Intelligent Traffic Signal Management System (CPS Platform)

**Student:** Mujjamil Hajju (B.Tech Computer Science & Information Technology)  
**Domain:** Cyber-Physical Systems (CPS), Artificial Intelligence, Intelligent Transportation Systems (ITS)  
**Date:** November 2026  
**Document Classification:** Architectural Inspection, Machine Learning Design & Execution Blueprint  

---

## 1. Executive Summary & Existing Repository Baseline

The existing project implements a verified, multi-stage Cyber-Physical System (CPS) for intelligent traffic signal regulation. The current verified baseline consists of:
* **Stages 1–7.2 Fully Operational:**
  1. Real-World Camera Validation (YOLOv8, 4-Direction Polygon ROIs, Virtual Tripwires, F1 = 94.8%).
  2. Multi-Modal Sensor Fusion & 0–100% Bayesian Confidence Scoring (Loop, IR, Ultrasonic).
  3. Adaptive Webster-CPS Signal Control ($5.0\text{s} \le G_i \le 25.0\text{s}$) & Mutual Exclusion Safety Conflict Matrix.
  4. Emergency Vehicle Preemption Lifecycle (Zero-latency green corridor clearance).
  5. CPS Fault Injection, Heartbeat Watchdog, & Safe Fixed-Time Fallback ($10\text{s}$).
  6. Multi-Intersection Arterial Coordination (Green Wave Network Offsets).
  7. Google Maps Real-World Traffic Intelligence (Places, Routes API, Zero-Hallucination Signal State).
  8. Stage 7.2 Multi-City Real-Time Intelligence (TomTom Flow Speeds km/h, Incidents, Pune, Mumbai, Bengaluru, Delhi).
* **System Metrics:**
  * **24/24 Automated Validation Test Suites Passing (100.0%)** via `run_master_validation.py`.
  * **64/64 Python Modules Passing Clean AST Syntax Verification** via `check_syntax.py`.
  * **Live Dual Interfaces:** Web Telemetry Gateway (`app.py` + `dashboard.html` on port 8050) & Native Pygame Desktop GUI (`main.py`, 1520x880).
  * **Existing 10-Table Database (`traffic_intelligence.db`):** `cities`, `road_segments`, `intersections`, `traffic_observations`, `traffic_incidents`, `camera_observations`, `sensor_observations`, `signal_telemetry`, `traffic_daily_summaries`, `provider_health`.

---

## 2. Global Intelligence Architecture (Stages 8–12)

The 5 new modules form a closed-loop Cyber-Physical Intelligence Pipeline:

```mermaid
flowchart LR
    subgraph Stage_8 [Stage 8: Prediction Engine]
        FE[Feature Engineering\nTemporal & Lag] --> ML[Hybrid GBDT + LSTM\nMulti-Horizon Models]
        ML --> PRED[Forecasts: 15, 30, 60, 120 min\nVolume, Speed, Delay, Queue]
    end

    subgraph Stage_9 [Stage 9: Problem & Recommendation]
        PRED --> ANOM[Anomaly & Problem Detector\n10 Problem Categories]
        ANOM --> RCA[Root Cause Analysis\nEvidence & Contributing Factors]
        RCA --> REC[Explainable Recommendations\nOperator Approval Interface]
    end

    subgraph Stage_10 [Stage 10: Scenario Lab]
        REC --> SIM[What-If Simulator\nVolume, Closures, Malfunctions]
        SIM --> COMP[Algorithm Comparison\nFixed vs Adaptive vs AI-Optimized]
    end

    subgraph Stage_11 [Stage 11: Digital Twin]
        SIM --> TWIN[City Digital Twin\nNetworkX Graph & GeoJSON]
        TWIN --> SYNC[Real-Time State Sync\nObservation Deviations]
    end

    subgraph Stage_12 [Stage 12: Cybersecurity & Resilience]
        SYNC --> SEC[AI Cybersecurity Engine\nIsolation Forest + Rule-Based IDS]
        SEC --> RES[Resilience Manager\nWatchdog & Failsafe Interlocks]
    end
```

---

## 3. Database Schema Extension (10 Additive Tables)

To preserve existing tables, 10 new tables are added via additive migration (zero destructive changes):

1. **`traffic_predictions`**: `(prediction_id, city_id, intersection_id, horizon_minutes, predicted_volume, predicted_speed_kmh, predicted_queue, predicted_wait_sec, congestion_prob, model_name, model_version, confidence, timestamp)`
2. **`prediction_evaluations`**: `(eval_id, prediction_id, actual_volume, actual_speed_kmh, actual_queue, mae, rmse, mape, error_percentage, evaluated_at)`
3. **`ml_model_registry`**: `(model_id, model_name, model_type, version, horizon_minutes, metrics_json, parameters_json, trained_at, is_active)`
4. **`traffic_problems`**: `(problem_id, city_id, intersection_id, category, severity, title, evidence_json, status, detected_at, resolved_at)`
5. **`traffic_recommendations`**: `(rec_id, problem_id, category, recommended_action, expected_impact, explanation, safety_envelope, status, created_at, approved_at)`
6. **`simulation_experiments`**: `(experiment_id, name, city_id, scenario_type, duration_sec, parameters_json, created_at)`
7. **`simulation_results`**: `(result_id, experiment_id, algorithm_name, avg_wait_sec, max_wait_sec, avg_queue, throughput, congestion_index, emissions_kg)`
8. **`digital_twin_states`**: `(state_id, city_id, active_nodes_count, flow_rate, active_incidents_count, sync_deviation, sync_status, timestamp)`
9. **`security_events`**: `(event_id, threat_type, severity, source_ip, targeted_component, payload_snippet, action_taken, detected_at)`
10. **`security_audit_logs`**: `(log_id, actor, action, endpoint, status_code, signature_valid, timestamp)`

---

## 4. Stage 8: AI-Powered Traffic Prediction Engine Detailed Specification

### 4.1 Prediction Horizons & Target Quantities
For any intersection across **Pune**, **Mumbai**, **Bengaluru**, and **Delhi**, forecasts will be generated across 4 standardized operational horizons:
* $\Delta t = 15 \text{ min}$ (Tactical signal phase split pre-emption)
* $\Delta t = 30 \text{ min}$ (Arterial corridor offset coordination)
* $\Delta t = 60 \text{ min}$ (Pre-peak congestion advisory & routing)
* $\Delta t = 120 \text{ min}$ (Metropolitan demand management & event planning)

### 4.2 Predicted Quantities
1. **Traffic Volume ($V_{t+\Delta t}$):** Predicted vehicles per hour along monitored corridors.
2. **Arrival Rate ($\lambda_{t+\Delta t}$):** Predicted vehicular inflow rate ($v/s$).
3. **Queue Length ($Q_{t+\Delta t}$):** Predicted stop-line vehicle queue (vehicles).
4. **Average Waiting Time ($W_{t+\Delta t}$):** Predicted driver delay (seconds).
5. **Congestion Probability ($P_{\text{cong}}$):** Logistic sigmoid probability $0.0 \le P \le 1.0$.
6. **Traffic Speed ($v_{t+\Delta t}$):** Predicted harmonic velocity in $\text{km/h}$.
7. **Peak Traffic Period:** Binary flag and window identification.

### 4.3 Feature Engineering Pipeline (`traffic_feature_engineering.py`)
To ensure zero temporal data leakage ($T_{\text{train}} < T_{\text{val}} < T_{\text{test}}$):
* **Cyclical Temporal Features:**
  $$\sin\left(\frac{2\pi \cdot \text{hour}}{24}\right), \quad \cos\left(\frac{2\pi \cdot \text{hour}}{24}\right)$$
  $$\sin\left(\frac{2\pi \cdot \text{day}}{7}\right), \quad \cos\left(\frac{2\pi \cdot \text{day}}{7}\right)$$
* **Lagged Velocity & Delay Features:**
  $$v_{t-15}, \quad v_{t-30}, \quad v_{t-60}, \quad \text{Delay}_{t-15}, \quad \text{Delay}_{t-30}$$
* **Rolling Statistics:**
  $$\mu_{60\text{m}}(v), \quad \sigma_{60\text{m}}(v), \quad \min_{60\text{m}}(v), \quad \max_{60\text{m}}(v)$$
* **Contextual Spatial & Incident Features:**
  $$\text{RoadType}_{\text{arterial/highway}}, \quad \text{SpeedLimit}, \quad \text{ActiveIncidents}_{\text{count}}, \quad \text{IncidentDelay}_{\text{sec}}$$

### 4.4 Multi-Model Architecture (`traffic_model_trainer.py`)
1. **Persistence & Historical Baseline:**
   $$\hat{y}_{t+\Delta t}^{\text{base}} = y_t$$
2. **Gradient Boosted Decision Tree (GBDT / XGBoost / LightGBM architecture):**
   * Tree ensemble capturing non-linear threshold splits, road capacities, and categorical features.
   * Native pure-NumPy vectorized decision tree booster with optional Scikit-Learn/XGBoost dynamic binding.
3. **Recurrent Temporal Model (LSTM / Recurrent Cell):**
   * Sequence-to-point temporal pattern extractor modeling morning/evening peak hysteresis.
   * Pure-NumPy vectorized LSTM cell implementation with optional PyTorch dynamic binding.
4. **Adaptive Meta-Ensemble Stacker:**
   * Dynamically weights model predictions based on historical validation variance for the target horizon.

### 4.5 Error Quantification & Evaluation Metrics (`prediction_evaluator.py`)
* **Mean Absolute Error (MAE):** $\text{MAE} = \frac{1}{N} \sum_{i=1}^N |y_i - \hat{y}_i|$
* **Root Mean Squared Error (RMSE):** $\text{RMSE} = \sqrt{\frac{1}{N} \sum_{i=1}^N (y_i - \hat{y}_i)^2}$
* **Mean Absolute Percentage Error (MAPE):** $\text{MAPE} = \frac{100\%}{N} \sum_{i=1}^N \left|\frac{y_i - \hat{y}_i}{y_i}\right|$
* **Coefficient of Determination ($R^2$):** $R^2 = 1 - \frac{\sum (y_i - \hat{y}_i)^2}{\sum (y_i - \bar{y})^2}$

---

## 5. Proposed File Inventory for Stage 8

| Module File | Architectural Responsibility |
| :--- | :--- |
| `traffic_feature_engineering.py` | Chronological splits, cyclical time encodings, lag metrics, outlier handling. |
| `traffic_model_registry.py` | Model serialization, hyperparameter tracking, versioning, metadata storage. |
| `traffic_model_trainer.py` | GBDT regressor, recurrent LSTM layer, baseline persistors, hyperparameter tuning. |
| `traffic_forecast_service.py` | Multi-horizon inference coordinator, database persistence into `traffic_predictions`. |
| `prediction_evaluator.py` | Ground-truth verification, horizon error degradation analysis, metric reporting. |
| `traffic_prediction_engine.py` | Central facade binding features, models, evaluations, and city configurations. |
| `test_traffic_prediction.py` | Automated unit test suite covering features, training, inference, and error metrics. |

---

## 6. Implementation Stages Roadmap (Stages 8–12)

* **Step 1: Stage 8 — AI-Powered Traffic Prediction Engine**
  * Implement feature engineering, model registry, hybrid GBDT/LSTM engines, multi-horizon forecast service, and evaluation suite.
  * Integrate into database (`traffic_predictions`, `prediction_evaluations`, `ml_model_registry`).
  * Add REST APIs (`/api/v2/predictions/*`) and web dashboard forecast cards.
* **Step 2: Stage 9 — AI Traffic Problem Detection & Recommendation Engine**
  * 10 anomaly types, root cause investigation, explainable recommendations, operator approvals.
* **Step 3: Stage 10 — What-If Scenario Simulator**
  * Isolated scenario lab, comparative algorithms (Fixed vs Adaptive vs AI-Optimized), metrics & reports.
* **Step 4: Stage 11 — City-Level Traffic Digital Twin**
  * Virtual road network, graph flow propagation, real-time observation synchronization.
* **Step 5: Stage 12 — AI Cybersecurity & CPS Resilience Engine**
  * Intrusion detection (rule-based + Isolation Forest), sensor spoofing/replay defense, fail-safe watchdog.
* **Step 6: Master Validation & Report Synthesis**
  * Master validation suite updated to 30+ suites, AST verification across all modules, final report.

---

## 7. Safety, Constraints, and Zero-Harm Guarantees
1. **Zero Regression:** All existing 24 validation test suites continue passing at 100%.
2. **Zero Hallucination:** Predictions are strictly tagged with uncertainty bounds, model version, and data freshness.
3. **Safety Interlock Primacy:** Predicted parameters cannot override hard real-time CPS constraints ($5.0\text{s} \le G_i \le 25.0\text{s}$, yellow $3.0\text{s}$, mutual exclusion).
4. **Isolated Simulation:** What-if scenarios and cyber attack simulations run strictly in memory without dispatching actuation commands.
