# STAGE 7.2 — PHASE 1: MULTI-CITY TRAFFIC INTELLIGENCE REPOSITORY AUDIT
## AI-Based Intelligent Traffic Signal Management System (CPS)

**Author:** Mujjamil Hajju (B.Tech Computer Science & Information Technology)  
**Domain:** Cyber-Physical Systems (CPS) & Intelligent Transportation Systems (ITS)  
**Document Classification:** Architectural Inspection, Provider Evaluation & Planning Report  
**Date:** November 2026  
**Status:** Phase 1 Complete (Inspection & Planning Only — Zero Files Modified)

---

## 1. Existing Project Architecture

The current project implements a layered Cyber-Physical System (CPS) for intelligent traffic signal regulation, integrating physical dynamics simulation, real-world camera computer vision, multi-modal sensor fusion, arterial coordination, and macroscopic real-world city corridor analysis.

```mermaid
flowchart TD
    subgraph Physical_Simulation_Domain [Physical Simulation Domain]
        V[Multi-Class Vehicles & Dynamics\nCars, Buses, Trucks, Motorcycles, Ambulances]
        PED[Pedestrian Crosswalks & Push-Buttons]
        SIG[Physical Traffic Signal Heads\nRed, Amber, Green Lamps]
    end

    subgraph Perception_Sensing_Layer [Perception & Sensor Fusion Layer]
        CAM[Real Camera & Video Ingestion\nWebcam, MP4/AVI, Polygon ROIs]
        CV[YOLOv8 & OpenCV Tracking\nTripwire Vehicle Counting, De-duplication]
        SIM_SENS[Sensor Simulator\nInductive Loop, Infrared, Ultrasonic]
        MGR[Sensor Manager\nFault Detection, Heartbeat, Availability]
        FUSION[Sensor Fusion Engine\nWeighted Consensus, Outlier Rejection]
        CONF[Confidence Scorer\n0-100% Reliability Matrix: High/Medium/Low]
    end

    subgraph Cyber_Control_Domain [Cyber-Physical Control Domain]
        CTRL[Adaptive Signal Controller\nArrival Rate Lambda & Dynamic Queue Balance]
        SAFETY[Safety Interlocks & Conflict Guard\nMin Green 5.0s, Max Green 25.0s, Yellow 3.0s]
        EM_MGR[Emergency Vehicle Preemption\nLifecycle: Request -> Clearance -> Grant -> Recovery]
        NET[Multi-Intersection Arterial Coordinator\nGreen Wave Progression Offsets]
    end

    subgraph Stage_7_City_Intelligence [Stage 7: Macro City Corridor Intelligence]
        GMAP[Google Maps Platform Client\nMaps JS, Places API, Routes API]
        INT_MGR[Intersection Manager\nCorridor Approaches, Presets]
        DELAY[Traffic Delay Calculator\nFormula: Delay % = T_traffic - T_static / T_static]
        CONGEST[Congestion Tier Analyzer\nLOW, MODERATE, HIGH, CRITICAL]
        SIG_PROV[Pluggable Signal State Provider\nZero-Hallucination: UNAVAILABLE Fail-Safe]
    end

    subgraph Command_Center_Telemetry [Unified Telemetry & Presentation]
        BRIDGE[Simulation Bridge Gateway\nThread-Safe Snapshots & Queue Commands]
        APP[Web Telemetry Gateway (app.py)\nHTTP/1.0 Server on Ports 8050 & 8055]
        DASH[Enterprise Dashboard (dashboard.html)\nResponsive Tailwind, Vector Maps, Chart.js]
        PYG[Native Pygame Desktop Center (main.py)\n1520 x 880 High-Resolution View]
    end

    Physical_Simulation_Domain --> Perception_Sensing_Layer
    Perception_Sensing_Layer --> Cyber_Control_Domain
    Stage_7_City_Intelligence --> Cyber_Control_Domain
    Cyber_Control_Domain --> Command_Center_Telemetry
```

---

## 2. Existing File and Module Inventory

An exhaustive AST and filesystem audit of the workspace reveals **50 Python source modules**, plus configuration, data, and dashboard files:

### A. Root Application & Core Simulation (14 Modules)
| File | Size | Role & Architecture Responsibility |
| :--- | :--- | :--- |
| `app.py` | 19,506 B | REST telemetry gateway and web server; runs HTTP server on port 8050 (alias 8055); serves dashboard, telemetry APIs, control endpoints, and city traffic routing. |
| `main.py` | 39,648 B | Native Pygame desktop command center (1520x880); renders intersection simulation, vehicle physics, traffic lights, and interactive HUD. |
| `dashboard.html` | 132,622 B | Single-page enterprise web dashboard with Tailwind CSS, Chart.js, Lucide icons, live canvas simulator, Stage 2 Sensor Fusion, and Stage 7 City Intelligence. |
| `simulation_bridge.py` | 10,874 B | Thread-safe singleton bridge exchanging command queues and telemetry between Python simulation and REST gateway. |
| `traffic_controller.py` | 15,837 B | Closed-loop adaptive traffic signal controller; calculates dynamic phase allocations based on queue pressures and arrival rates ($\lambda$). |
| `traffic_signal.py` | 3,938 B | Finite-state machine modeling signal head states (`RED`, `YELLOW`, `GREEN`) and countdown timers. |
| `vehicle.py` | 13,459 B | Multi-class kinematics simulator (Car, Bus, Truck, Motorcycle, Emergency Ambulance) with car-following logic and deceleration bounds. |
| `ui_components.py` | 10,994 B | Desktop UI drawing primitives, metric cards, graphs, and buttons for Pygame display. |
| `pedestrian_manager.py` | 4,245 B | Pedestrian crosswalk coordinator; handles push-button calls, pedestrian clearance phases (7.0s), and vehicle hold interlocks. |
| `emergency_manager.py` | 4,648 B | Emergency vehicle preemption coordinator; implements deterministic lifecycle ($T_{req} \to T_{yel} \to T_{grant} \to T_{clear} \to T_{rec}$) with all-red hold. |
| `scenario_manager.py` | 6,528 B | Predefined scenario orchestrator (Morning Rush, Evening Rush, Incident Blockage, Rainy Conditions, Midnight Low). |
| `intersection_node.py` | 5,109 B | Represents an individual intersection node inside an arterial network corridor. |
| `network_manager.py` | 14,816 B | Arterial corridor coordinator; calculates Green Wave offsets ($\phi_i = \frac{d}{v} \pmod C$) across sequential nodes. |
| `research_validator.py` | 13,369 B | Multi-seed statistical benchmark engine ($N=10$, 95% Confidence Intervals) evaluating vehicle waiting times and queue lengths. |

### B. Stage 1: Real-World Camera & Computer Vision (7 Modules)
| File | Size | Role & Architecture Responsibility |
| :--- | :--- | :--- |
| `real_camera.py` | 6,288 B | Video stream ingestion wrapper supporting physical webcams (DirectShow/V4L2) and MP4/AVI recorded footage. |
| `vehicle_detector.py` | 7,599 B | Real-time vehicle detection using OpenCV background subtraction and YOLOv8 neural network inference. |
| `vehicle_tracker.py` | 6,239 B | Centroid distance-tracking tracker preventing double-counting across successive frames. |
| `roi_manager.py` | 5,347 B | Configures four-direction polygonal Regions of Interest (North, South, East, West) and virtual counting tripwires. |
| `vehicle_counter.py` | 6,038 B | Directional tripwire counter with vector crossing detection and duplicate prevention. |
| `cv_evaluator.py` | 7,427 B | Ground-truth verification engine computing Precision, Recall, and F1-score across directional video feeds. |
| `camera_validator.py` | 9,938 B | Central camera validation harness orchestrating video ingestion, CV counting, telemetry, and CSV/JSON reporting. |

### C. Stage 2: Sensor Fusion & Confidence Scoring (6 Modules)
| File | Size | Role & Architecture Responsibility |
| :--- | :--- | :--- |
| `sensor_simulator.py` | 20,504 B | Generates lane-wise readings for Inductive Loop Detectors, Infrared sensors, and Ultrasonic sensors under varying traffic regimes and failure modes. |
| `sensor_manager.py` | 13,041 B | Aggregates and validates incoming sensor telemetry; detects stale channels ($>3.0\text{s}$), out-of-range spikes, and hardware disconnections. |
| `sensor_fusion.py` | 11,982 B | Calibrated Bayesian-weighted sensor fusion combining camera counts and physical sensor readings with outlier rejection. |
| `confidence_scorer.py` | 11,852 B | Computes 0–100% system confidence based on availability (25%), camera reliability (25%), health (20%), consensus (15%), and freshness (15%). |
| `traffic_density_estimator.py` | 8,482 B | Evaluates lane-wise congestion levels (`LOW`, `MODERATE`, `HIGH`, `CRITICAL`) using fused queue counts and lane capacities. |
| `fusion_evaluator.py` | 16,235 B | Automated benchmark harness evaluating sensor fusion accuracy across 12 distinct edge-case operational scenarios. |

### D. Stage 7: City Traffic Intelligence Subsystem (`stage7_city_intelligence/`) (13 Modules)
| File | Size | Role & Architecture Responsibility |
| :--- | :--- | :--- |
| `__init__.py` | 1,440 B | Package exports for all Stage 7 classes and singleton factory accessors. |
| `google_maps_client.py` | 6,523 B | HTTP client for Google Maps Platform using standard library `urllib.request`; enforces browser/server key isolation and offline fallback. |
| `places_search.py` | 8,455 B | Places API (New) integration for location autocomplete and place details with pre-calibrated Indian intersection presets. |
| `geocoding_service.py` | 4,191 B | Forward address geocoding and reverse coordinate translation with latitude/longitude bounds checking. |
| `traffic_layer_config.py` | 2,267 B | Dark-mode map styling and configuration generator for `google.maps.TrafficLayer`. |
| `routes_traffic_client.py` | 6,559 B | Routes API client requesting `TRAFFIC_AWARE` durations, static durations, encoded polylines, and speed degradation intervals. |
| `traffic_delay_calculator.py` | 1,493 B | Deterministic delay percentage calculation: $\text{Delay \%} = \frac{T_{\text{traffic}} - T_{\text{static}}}{T_{\text{static}}} \times 100\%$. |
| `congestion_analyzer.py` | 3,036 B | Categorizes road corridors into project-defined tiers (`LOW`, `MODERATE`, `HIGH`, `CRITICAL`) with disclaimer labeling. |
| `intersection_manager.py` | 8,784 B | Multi-way intersection registry supporting arbitrary inflow approaches (Pune, Mumbai, Bengaluru, Delhi presets). |
| `approach_analyzer.py` | 5,037 B | Directional approach analysis; evaluates travel times, delay percentages, speed profiles, and priority rankings (#1 to #4). |
| `signal_state_provider.py` | 4,080 B | Pluggable municipal signal interface; strictly reports `ACTUAL SIGNAL STATUS: UNAVAILABLE` when no hardware feed is linked. |
| `traffic_intelligence.py` | 6,942 B | Synthesizes Google macroscopic delay % into CPS-constrained adaptive signal green splits ($5.0\text{s} \le G_i \le 25.0\text{s}$). |
| `city_data_validator.py` | 4,453 B | Validates coordinate ranges ($-90^\circ \le \text{lat} \le 90^\circ$, $-180^\circ \le \text{lng} \le 180^\circ$), non-negative travel times, and geometric sanity. |

### E. Test & Validation Harnesses (17 Suites)
| File | Size | Role & Architecture Responsibility |
| :--- | :--- | :--- |
| `run_master_validation.py` | 4,329 B | Master test harness running all 17 test suites across all stages; outputs 100% pass verification summary. |
| `check_syntax.py` | 2,599 B | Verifies AST syntax across all 50 Python modules in the repository. |
| `test_real_camera_validation.py` | 13,832 B | Automated tests for Stage 1 video ingestion, ROI polygons, tripwires, and camera fallback. |
| `test_stage2_research.py` | 3,899 B | Multi-seed research statistical validation tests. |
| `test_stage3_adaptive.py` | 3,225 B | Tests adaptive green duration bounds and minimum/maximum constraints. |
| `test_stage3_camera.py` | 21,154 B | Tests camera calibration, perspective bounds, and detection reliability. |
| `test_stage4_emergency.py` | 2,377 B | Tests emergency vehicle preemption lifecycle and all-red hold. |
| `test_stage5_faults.py` | 3,944 B | Tests sensor failure injection, stale heartbeats, and fail-safe recovery. |
| `test_stage5_bridge.py` | 5,846 B | Tests SimulationBridge command queues, telemetry snapshots, and thread safety. |
| `test_stage6_network.py` | 5,159 B | Tests multi-intersection Green Wave offsets and arterial coordination. |
| `test_sensor_fusion.py` | 11,452 B | Tests Stage 2 multi-modal sensor fusion across 12 operational scenarios. |
| `test_confidence_scorer.py` | 9,937 B | Tests 0–100% confidence scoring, criteria weighting, and low-confidence fallback. |
| `test_google_maps_client.py` | 2,974 B | Tests Google Maps HTTP gateway, mock mode, and credential isolation. |
| `test_places_search.py` | 2,370 B | Tests Places API autocomplete and coordinate extraction. |
| `test_routes_traffic.py` | 2,728 B | Tests Routes API traffic-aware durations and speed intervals. |
| `test_congestion_analysis.py` | 3,550 B | Tests delay percentage formula and tier classification boundaries. |
| `test_signal_state_provider.py` | 2,345 B | Tests pluggable municipal signal provider and zero-hallucination fail-safe. |
| `test_stage7_integration.py` | 6,812 B | End-to-end integration test combining Google Maps traffic and CPS adaptive splits. |
| `test_safety_regression.py` | 23,395 B | Master CPS safety regression suite with 25+ assertions verifying conflict matrices and safety invariants. |

---

## 3. Analysis of Existing Traffic Data Sources

### A. Current Implementation Breakdown
The existing Stage 7 implementation queries the **Google Maps Platform** via `stage7_city_intelligence/google_maps_client.py` and `routes_traffic_client.py`:

```
Client Request -> GoogleMapsClient -> Google Routes API (computeRoutes)
                  Headers: X-Goog-Api-Key, X-Goog-FieldMask
                  Body: origin, destination, routingPreference: TRAFFIC_AWARE
                  Response: duration, staticDuration, distanceMeters, speedReadingIntervals
```

### B. Fields Actually Returned
* `traffic_duration_sec`: Traffic-aware travel duration in seconds ($T_{\text{traffic}}$).
* `static_duration_sec`: Free-flow uncongested travel duration in seconds ($T_{\text{static}}$).
* `distance_meters`: Physical corridor length in meters.
* `speed_intervals`: Segments of road categorized as `NORMAL`, `SLOW`, or `TRAFFIC_JAM`.
* `polyline`: Encoded polyline geometry for corridor visualization.

### C. Why Current Traffic Data is Limited
Through repository inspection, the current traffic implementation has the following limitations:

1. **Spot/Point-to-Point Approach Corridors Only:**
   - Currently, traffic is only queried along **individual 500-meter approach vectors** leading directly into an intersection centroid (e.g., 4 approaches for Pune University Circle).
   - There is **no city-wide arterial network coverage**, no monitoring of outer ring roads, expressways, or parallel bypass routes.

2. **No Real-Time Traffic Incidents:**
   - Google Maps Routes API provides speed degradation intervals along a route, but **does not provide structured, queryable incident feeds** (e.g., specific vehicle collisions, lane blockages, roadworks, hazardous road closures, or incident severity timestamps).

3. **No Speed Telemetry in km/h:**
   - Google Routes API returns durations ($T_{\text{traffic}}$ and $T_{\text{static}}$) and qualitative labels (`SLOW`, `TRAFFIC_JAM`). It does **not provide direct road segment current speed (km/h) or free-flow reference speed (km/h)**.

4. **No Historical Persistence or Daily Trends:**
   - Traffic queries are transient: they are calculated when requested and temporarily cached in memory.
   - There is **no database storage**, no historical logging of hourly congestion trends, no daily summary tables, and no peak-hour comparative analytics.

5. **Single-Provider Dependency & Cost Vulnerability:**
   - Relying exclusively on Google Maps Platform exposes the system to provider downtime, strict rate limits, and high API consumption costs ($15–$20 per 1,000 requests for advanced Routes computations).
   - When no Google API key is configured, the system relies on an offline calibrated physics simulator.

---

## 4. TomTom Traffic Platform Integration Feasibility

### A. Why TomTom?
TomTom is a global leader in automotive-grade real-time traffic data, widely utilized by municipal transportation departments and automotive OEMs. Integrating TomTom creates a **dual-provider, multi-source Cyber-Physical Traffic Intelligence Platform**.

### B. TomTom Traffic Flow API (v4 / v5)
* **Primary Endpoint:**
  ```http
  GET https://api.tomtom.com/traffic/services/4/flowSegmentData/{style}/{zoom}/{format}?key={API_KEY}&point={lat},{lon}&unit=KMPH
  ```
* **Supported Styles:** `absolute`, `relative`, `relative-delay`.
* **Key Fields Returned:**
  * `currentSpeed`: Current harmonic average speed on the road segment (km/h).
  * `freeFlowSpeed`: Uncongested reference speed under free-flowing conditions (km/h).
  * `currentTravelTime`: Travel duration across the road segment (seconds).
  * `freeFlowTravelTime`: Baseline travel duration across the road segment (seconds).
  * `confidence`: Float between `0.0` and `1.0` indicating sensor observation confidence.
  * `roadClosure`: Boolean flag indicating whether the segment is closed to traffic.
  * `coordinates`: List of `[latitude, longitude]` points defining the road segment geometry.

### C. TomTom Traffic Incidents API (v5)
* **Primary Endpoint:**
  ```http
  GET https://api.tomtom.com/traffic/services/5/incidentDetails?key={API_KEY}&bbox={minLon},{minLat},{maxLon},{maxLat}&fields={incidents{type,geometry{type,coordinates},properties{id,iconCategory,magnitudeOfDelay,events{description,code},startTime,endTime,from,to,length,delay}}}&language=en-GB
  ```
* **Key Fields Returned:**
  * `id`: Globally unique incident identifier.
  * `iconCategory`: Standardized incident classification:
    * `1`: Accident / Collision
    * `2`: Fog / Reduced Visibility
    * `3`: Dangerous Conditions
    * `6`: Traffic Jam / Severe Queue
    * `7`: Lane Closure
    * `8`: Road Closure / Complete Blockage
    * `9`: Road Works / Construction
    * `14`: Broken-Down Vehicle
  * `magnitudeOfDelay`: Severity rating (`0`: Unknown, `1`: Minor, `2`: Moderate, `3`: Major, `4`: Undefined/Blocking).
  * `delay`: Estimated delay added to traffic transit in seconds.
  * `length`: Affected road segment length in meters.
  * `from` / `to`: Street names delimiting the incident zone.
  * `startTime` / `endTime`: UTC ISO-8601 timestamps.

### D. Geographic Coverage in Target Indian Cities
TomTom has comprehensive real-time traffic flow and incident tracking across all 4 target cities:
1. **Pune, Maharashtra:** Complete arterial coverage (Old Pune-Mumbai Highway, Pune-Bangalore Highway, Senapati Bapat Rd, Paud Rd, Ahmednagar Rd).
2. **Mumbai, Maharashtra:** Complete metropolitan coverage (Western Express Highway, Eastern Express Highway, Bandra-Worli Sea Link, SV Road, LBS Marg).
3. **Bengaluru, Karnataka:** Complete coverage (Outer Ring Road, Hosur Road, Bellary Road, Old Madras Road, Electronic City Flyover).
4. **Delhi, India:** Complete metropolitan coverage (Ring Road, Outer Ring Road, Delhi-Gurgaon Expressway, Mathura Road, Vikas Marg, Barakhamba Road).

### E. Account Requirements, Quotas & Licensing
* **Evaluation Quota:** TomTom provides **2,500 free API transactions per day** across Flow, Incidents, and Routing without requiring upfront credit card billing.
* **Authentication:** Uniform query parameter authentication (`?key={TOMTOM_API_KEY}`).
* **Data Licensing Compliance:**
  * Real-time traffic display is fully permitted.
  * Intermediate operational caching (2–5 minutes TTL) to prevent redundant queries is compliant.
  * Aggregated statistical daily summaries (hourly average speeds, total incident counts) are compliant for research and academic evaluation.

---

## 5. Proposed Multi-City Architecture

To ensure new cities can be added via **configuration files (JSON/YAML) without modifying core application code**, the architecture is structured around a **Provider-Agnostic Multi-City Intelligence Core**:

```mermaid
flowchart TD
    subgraph Configuration_Store [Declarative Configuration Store]
        PUNE_CONF[pune.json\nBounds, Corridors, Intersections]
        MUM_CONF[mumbai.json\nBounds, Corridors, Intersections]
        BLR_CONF[bengaluru.json\nBounds, Corridors, Intersections]
        DEL_CONF[delhi.json\nBounds, Corridors, Intersections]
        REGISTRY[city_registry.py\nDynamic City Loader & Validator]
    end

    subgraph Ingestion_Layer [Multi-Provider Ingestion Engine]
        SCHED[Traffic Collection Scheduler\nConfigurable Interval per City: 60-300s]
        TT_FLOW[TomTom Flow Client\nSpeed km/h, Free-Flow, Confidence]
        TT_INC[TomTom Incidents Client\nAccidents, Closures, Jams, Delays]
        GM_ROUTES[Google Routes Client\nCorridor Delay %, Speed Intervals]
        PROV_MGR[Provider Health & Failover Manager\nTracks Latency, Status 200/401/429, Fallback]
    end

    subgraph Persistence_Layer [Persistence & Storage Layer]
        SQL_STORE[PostgreSQL/PostGIS or SQLite Dual-Mode\nSpatial Tables & Time-Series Observations]
        MEM_CACHE[In-Memory Fast Cache\nLatest Observations & GeoJSON Polygons]
    end

    subgraph Analytics_Engine [Daily Traffic Analytics Engine]
        CORR_CALC[Congestion & Delay Aggregator\nAverage Speed, Median Speed, Delay %]
        INC_ANALYZER[Incident Impact Analyzer\nActive Hotspots & Clearance Times]
        HOURLY_TREND[Hourly Trend Generator\nPeak Hour Detection & Daily Comparison]
        CPS_SYNTH[CPS Signal Recommendation Bridge\nTransforms City Delays to Signal Splits]
    end

    subgraph API_Dashboard [REST Endpoints & Dashboard]
        REST_API[REST API: /api/city/*\nMulti-City Switcher, Incidents, Heatmaps]
        UI_DASH[Dashboard UI: Stage 7.2 Multi-City\nInteractive City Selector, Incident Board]
    end

    PUNE_CONF --> REGISTRY
    MUM_CONF --> REGISTRY
    BLR_CONF --> REGISTRY
    DEL_CONF --> REGISTRY
    REGISTRY --> SCHED

    SCHED --> TT_FLOW
    SCHED --> TT_INC
    SCHED --> GM_ROUTES

    TT_FLOW --> PROV_MGR
    TT_INC --> PROV_MGR
    GM_ROUTES --> PROV_MGR

    PROV_MGR --> MEM_CACHE
    PROV_MGR --> SQL_STORE

    SQL_STORE --> Analytics_Engine
    MEM_CACHE --> Analytics_Engine

    Analytics_Engine --> REST_API
    REST_API --> UI_DASH
```

### City Specification Schema (Example: Pune)
Each city is defined by a self-contained configuration profile:
```json
{
  "city_id": "pune",
  "name": "Pune",
  "state": "Maharashtra",
  "country": "India",
  "center": { "lat": 18.5204, "lng": 73.8567 },
  "bounding_box": {
    "min_lat": 18.4200, "min_lng": 73.7400,
    "max_lat": 18.6200, "max_lng": 73.9600
  },
  "collection_interval_sec": 120,
  "enabled_providers": ["tomtom", "google_maps"],
  "monitored_segments": [
    {
      "segment_id": "pune_seg_ganeshkhind",
      "name": "Ganeshkhind Road",
      "road_type": "arterial",
      "start_point": { "lat": 18.5310, "lng": 73.8440 },
      "end_point": { "lat": 18.5398, "lng": 73.8322 },
      "length_meters": 1800,
      "nominal_speed_limit_kmh": 50
    }
  ],
  "monitored_intersections": ["pune_univ_circle", "pune_chandani_chowk"]
}
```

---

## 6. Proposed Database Schema

To support time-series traffic analytics, incident tracking, and multi-city reporting while preserving all existing project records, a **relational database schema** (compatible with **PostgreSQL with PostGIS** in production, with seamless zero-dependency **SQLite** local fallback) is designed.

```mermaid
erDiagram
    CITIES ||--o{ ROAD_SEGMENTS : contains
    CITIES ||--o{ INTERSECTIONS : contains
    CITIES ||--o{ TRAFFIC_INCIDENTS : occurs_in
    CITIES ||--o{ TRAFFIC_DAILY_SUMMARIES : summarizes
    ROAD_SEGMENTS ||--o{ TRAFFIC_OBSERVATIONS : records
    INTERSECTIONS ||--o{ CAMERA_OBSERVATIONS : captures
    INTERSECTIONS ||--o{ SENSOR_OBSERVATIONS : detects
    INTERSECTIONS ||--o{ SIGNAL_TELEMETRY : regulates
    CITIES ||--o{ PROVIDER_HEALTH : monitors

    CITIES {
        varchar city_id PK
        varchar name
        varchar state
        varchar country
        decimal center_lat
        decimal center_lng
        decimal bbox_min_lat
        decimal bbox_min_lng
        decimal bbox_max_lat
        decimal bbox_max_lng
        int collection_interval_sec
        boolean is_active
        timestamp created_at
    }

    ROAD_SEGMENTS {
        varchar segment_id PK
        varchar city_id FK
        varchar name
        varchar road_type
        decimal start_lat
        decimal start_lng
        decimal end_lat
        decimal end_lng
        decimal length_meters
        int speed_limit_kmh
        boolean is_monitored
    }

    INTERSECTIONS {
        varchar intersection_id PK
        varchar city_id FK
        varchar name
        decimal center_lat
        decimal center_lng
        int approaches_count
        boolean is_active
    }

    TRAFFIC_OBSERVATIONS {
        bigint observation_id PK
        varchar segment_id FK
        varchar provider
        decimal current_speed_kmh
        decimal free_flow_speed_kmh
        decimal travel_time_sec
        decimal free_flow_travel_time_sec
        decimal delay_percentage
        varchar congestion_tier
        decimal confidence_score
        boolean is_simulated
        timestamp recorded_at
    }

    TRAFFIC_INCIDENTS {
        varchar incident_id PK
        varchar city_id FK
        varchar provider
        varchar icon_category
        varchar description
        int severity_magnitude
        decimal delay_seconds
        decimal length_meters
        decimal location_lat
        decimal location_lng
        timestamp start_time
        timestamp end_time
        boolean is_active
        timestamp last_seen_at
    }

    CAMERA_OBSERVATIONS {
        bigint camera_obs_id PK
        varchar intersection_id FK
        decimal fps
        int count_north
        int count_south
        int count_east
        int count_west
        decimal precision_score
        decimal recall_score
        decimal f1_score
        timestamp recorded_at
    }

    SENSOR_OBSERVATIONS {
        bigint sensor_obs_id PK
        varchar intersection_id FK
        int fused_north
        int fused_south
        int fused_east
        int fused_west
        decimal confidence_pct
        varchar confidence_tier
        timestamp recorded_at
    }

    SIGNAL_TELEMETRY {
        bigint telemetry_id PK
        varchar intersection_id FK
        varchar active_phase
        decimal current_green_north
        decimal current_green_south
        decimal current_green_east
        decimal current_green_west
        boolean emergency_active
        boolean pedestrian_active
        timestamp recorded_at
    }

    TRAFFIC_DAILY_SUMMARIES {
        bigint summary_id PK
        varchar city_id FK
        date summary_date
        decimal avg_speed_kmh
        decimal median_speed_kmh
        decimal avg_delay_percentage
        varchar peak_hour
        int total_incidents_recorded
        int total_observations_recorded
        decimal data_coverage_pct
        timestamp generated_at
    }

    PROVIDER_HEALTH {
        bigint health_id PK
        varchar provider_name
        varchar city_id FK
        varchar status
        int last_status_code
        decimal response_time_ms
        int consecutive_failures
        timestamp checked_at
    }
```

### Table Specifications & Indexing Strategy

1. **`cities`**:
   - `PK`: `city_id` (varchar(32))
   - Indexes: Index on `(is_active)`.

2. **`road_segments`**:
   - `PK`: `segment_id` (varchar(64)), `FK`: `city_id` $\to$ `cities.city_id`
   - Indexes: Index on `(city_id, is_monitored)`.

3. **`intersections`**:
   - `PK`: `intersection_id` (varchar(64)), `FK`: `city_id` $\to$ `cities.city_id`
   - Indexes: Index on `(city_id)`.

4. **`traffic_observations`**:
   - `PK`: `observation_id` (bigserial / integer autoincrement), `FK`: `segment_id` $\to$ `road_segments.segment_id`
   - Indexes: Composite index on `(segment_id, recorded_at DESC)`, index on `(recorded_at)`.
   - **Data Retention:** Retain high-resolution raw observations for **14 days**; roll up into `traffic_daily_summaries` thereafter.

5. **`traffic_incidents`**:
   - `PK`: `incident_id` (varchar(128)), `FK`: `city_id` $\to$ `cities.city_id`
   - Indexes: Index on `(city_id, is_active)`, index on `(last_seen_at DESC)`.

6. **`camera_observations`**:
   - `PK`: `camera_obs_id`, `FK`: `intersection_id` $\to$ `intersections.intersection_id`
   - Indexes: Index on `(intersection_id, recorded_at DESC)`.

7. **`sensor_observations`**:
   - `PK`: `sensor_obs_id`, `FK`: `intersection_id` $\to$ `intersections.intersection_id`
   - Indexes: Index on `(intersection_id, recorded_at DESC)`.

8. **`signal_telemetry`**:
   - `PK`: `telemetry_id`, `FK`: `intersection_id` $\to$ `intersections.intersection_id`
   - Indexes: Index on `(intersection_id, recorded_at DESC)`.

9. **`traffic_daily_summaries`**:
   - `PK`: `summary_id`, `FK`: `city_id` $\to$ `cities.city_id`
   - Indexes: Unique composite index on `(city_id, summary_date)`.
   - **Data Retention:** Retain permanently for multi-year academic and research trend analysis.

10. **`provider_health`**:
    - `PK`: `health_id`, `FK`: `city_id` $\to$ `cities.city_id`
    - Indexes: Index on `(provider_name, checked_at DESC)`.

---

## 7. Daily Traffic Analytics Architecture

The Stage 7.2 analytics engine computes multi-city metrics while strictly preserving scientific provenance:

### A. Metrics Formulation
1. **Normalized Delay Percentage:**
   $$\text{Delay \%} = \left(\frac{T_{\text{travel}} - T_{\text{free\_flow}}}{T_{\text{free\_flow}}}\right) \times 100\%$$
2. **Speed Degradation Index (SDI):**
   $$\text{SDI} = 1.0 - \left(\frac{V_{\text{current}}}{V_{\text{free\_flow}}}\right)$$
   *(Clamped between $0.0$ for free-flowing traffic and $1.0$ for total gridlock).*
3. **Data Coverage Percentage:**
   $$\text{Coverage \%} = \left(\frac{\text{Observed Monitored Segments in Window}}{\text{Total Monitored Segments}}\right) \times 100\%$$
4. **Stale Data Percentage:**
   $$\text{Stale \%} = \left(\frac{\text{Observations older than } 2 \times \Delta t_{\text{refresh}}}{\text{Total Observations}}\right) \times 100\%$$

### B. Scientific Provenance Rules
* **Never Infer Vehicle Counts from Speed:** Speed and travel times reflect macroscopic fluid continuum flow; they **must never be converted into single-lane vehicle counts**.
* **Explicit Status Labeling:** Every observation and analytic record must be tagged with its provenance state:
  * `LIVE`: Authenticated real-time external API response within freshness window.
  * `CACHED`: Valid observation served from local TTL cache ($< 300\text{s}$).
  * `STALE`: Observation exceeded freshness window but no newer data is available.
  * `SIMULATED`: Generated by offline calibrated physics model (for offline testing).
  * `UNAVAILABLE`: Provider feed unreachable or municipal controller disconnected.

---

## 8. Dashboard Integration Plan

The existing `dashboard.html` is an enterprise-grade interface. Stage 7.2 additions will be integrated **without breaking or replacing any existing component**:

```
Existing Layout:
[Header: Live Date, Clock, Profile]
[Sidebar Nav: Dashboard, Simulation, Analytics, Control, Camera Val, Sensor Fusion, City Intelligence]
[Main Content:]
  ├── Real-Time Simulation Canvas (simCanvas)
  ├── Live Traffic Metric Cards
  ├── Signal Phase Visualizer & Control Panel
  ├── Camera Validation Telemetry Card (Stage 1)
  ├── Sensor Fusion & Confidence Scoring Card (Stage 2)
  └── City Traffic Intelligence Section (Stage 7.0)
```

### Proposed Stage 7.2 Enhancements:
1. **City Selection Bar:**
   Add a tabbed city switcher at the top of `#city-intelligence-section`:
   `[ 📍 Pune ]  [ 📍 Mumbai ]  [ 📍 Bengaluru ]  [ 📍 Delhi ]  [ + Add Custom City ]`
2. **City-Wide KPI Summary Row:**
   - Monitored Road Segments & Coverage %
   - Average City Speed vs Free-Flow Baseline
   - Active Incidents Count & Severe Bottlenecks
   - Provider Status (TomTom & Google Maps health indicators)
3. **Dual Map Visualization:**
   - Toggle between **Corridor Micro-View** (current intersection approaches) and **City Macro-View** (arterial segment network with TomTom Flow vectors and Incident markers).
4. **Incident Bulletin Board:**
   - Expandable panel showing active collisions, roadworks, and traffic jams with delay estimates and timestamps.
5. **Daily Hourly Trend Sparkline:**
   - 24-hour speed profile graph highlighting AM Peak (08:00–11:00) and PM Peak (17:00–20:00).

---

## 9. Security, Authentication & Reliability Plan

### A. API Key Security & Isolation
* **Zero Frontend Exposure:** TomTom API keys and Google Maps Server API keys **must NEVER be sent to the browser**. All external requests are executed server-side in Python.
* **Separation of Concerns:**
  * Browser: Only receives client-safe rendered GeoJSON/SVG payloads and the restricted Maps JS browser key.
  * Server: Holds `TOMTOM_API_KEY` and `GOOGLE_MAPS_SERVER_API_KEY` in `.env` / environment variables.

### B. Reliability & Fault Handling
1. **HTTP Timeouts & Non-Blocking Execution:**
   - All external requests use strict timeouts ($3.5\text{s}$ max).
   - Server never blocks dashboard rendering on external API calls; queries run asynchronously or serve from cache.
2. **Exponential Backoff & Rate Limit Handling:**
   - Handles HTTP `429 Too Many Requests` with automatic exponential backoff ($2^n \times 250\text{ms}$).
   - Handles HTTP `401 Unauthorized` / `403 Forbidden` by logging alerts and falling back to offline deterministic mode.
3. **Failure Isolation Between Cities:**
   - If TomTom fails for Bengaluru, it **must not disrupt** ongoing monitoring for Pune, Mumbai, or Delhi.
4. **Offline Mock Mode Preservation:**
   - Full deterministic mock engine must remain available so students and evaluators can run the entire platform with zero internet or API billing.

---

## 10. Existing Modules That Must Remain Untouched

To preserve 100% backward compatibility and test suite integrity, the following modules **must not be modified, deleted, or refactored**:

1. `sensor_simulator.py` (Stage 2 Sensor Simulation)
2. `traffic_signal.py` (Core Traffic Light FSM)
3. `traffic_controller.py` (Adaptive Optimization Logic)
4. `vehicle.py` (Vehicle Kinematics & Physics)
5. `ui_components.py` (Pygame Display Primitives)
6. `cv_module.py` (Computer Vision Core)
7. `pedestrian_manager.py` (Pedestrian Crossing Logic)
8. `emergency_manager.py` (Emergency Preemption Lifecycle)
9. `scenario_manager.py` (Preset Traffic Regimes)
10. `simulation_bridge.py` (Telemetry Snapshot Bridge)
11. `intersection_node.py` (Network Node Graph)
12. `network_manager.py` (Green Wave Coordination)
13. `research_validator.py` (Multi-Seed Statistical Engine)
14. `evaluate_performance.py` (Performance Evaluator)
15. `real_camera.py` (Camera Ingestion)
16. `vehicle_detector.py` (YOLO / Background Subtraction)
17. `vehicle_tracker.py` (Centroid Tracker)
18. `roi_manager.py` (Polygon ROI Config)
19. `vehicle_counter.py` (Tripwire Vehicle Counter)
20. `cv_evaluator.py` (F1 Evaluation)
21. `camera_validator.py` (Stage 1 Validator)
22. `sensor_manager.py` (Stage 2 Sensor Manager)
23. `sensor_fusion.py` (Stage 2 Fusion Engine)
24. `confidence_scorer.py` (Stage 2 Confidence Engine)
25. `traffic_density_estimator.py` (Stage 2 Density Estimator)
26. `fusion_evaluator.py` (Stage 2 Evaluator)
27. All existing 17 test suites (`test_*.py`).

---

## 11. New Files and Modules Required for Stage 7.2

The following new modules are proposed for Stage 7.2 implementation:

| Module Path | Proposed Responsibility |
| :--- | :--- |
| `stage7_city_intelligence/tomtom_client.py` | Native HTTP client for TomTom Traffic Flow and Incidents APIs with key management and mock fallback. |
| `stage7_city_intelligence/tomtom_flow_service.py` | Extracts current speed, free-flow speed, travel time, and flow confidence per road segment. |
| `stage7_city_intelligence/tomtom_incidents_service.py` | Queries bounding-box incidents, categorizes accidents/closures/jams, and extracts delay magnitudes. |
| `stage7_city_intelligence/city_registry.py` | Declarative city loader; parses city configuration files and manages monitored segment inventories. |
| `stage7_city_intelligence/multi_city_manager.py` | Central multi-city orchestrator coordinating data collection across Pune, Mumbai, Bengaluru, Delhi. |
| `stage7_city_intelligence/traffic_database.py` | Relational storage interface (SQLite dual-mode with PostgreSQL compatibility) implementing the 10-table schema. |
| `stage7_city_intelligence/daily_analytics_engine.py` | Aggregates time-series observations into hourly profiles, peak-hour detection, and daily city summaries. |
| `stage7_city_intelligence/cities/pune.json` | Declarative city geometry, arterial road segments, and intersection coordinates for Pune. |
| `stage7_city_intelligence/cities/mumbai.json` | Declarative city geometry, arterial road segments, and intersection coordinates for Mumbai. |
| `stage7_city_intelligence/cities/bengaluru.json` | Declarative city geometry, arterial road segments, and intersection coordinates for Bengaluru. |
| `stage7_city_intelligence/cities/delhi.json` | Declarative city geometry, arterial road segments, and intersection coordinates for Delhi. |
| `test_tomtom_client.py` | Automated unit tests for TomTom HTTP transport, authentication, and mock responses. |
| `test_tomtom_flow.py` | Automated unit tests for Flow segment data, speed metrics, and confidence bounds. |
| `test_tomtom_incidents.py` | Automated unit tests for Incident parsing, categories, delays, and severity magnitudes. |
| `test_multi_city_manager.py` | Automated tests for multi-city registration, bounding box validation, and city switching. |
| `test_traffic_database.py` | Automated tests for database CRUD, time-series retention, and daily summary generation. |
| `test_daily_analytics.py` | Automated tests for SDI formula, coverage calculation, and peak-hour detection. |

---

## 12. Dependency Installation Requirements

* **Zero Mandatory Third-Party Networking Dependencies:**
  All TomTom API requests will be implemented using Python's standard library `urllib.request` and `json`, maintaining the project's zero external HTTP dependency standard.
* **Database Driver (Optional / Progressive Enhancement):**
  * Local/Offline Default: **SQLite (`sqlite3`)** — Included with Python standard library. Zero installation required.
  * Production Deployment: **`psycopg2-binary`** or **`asyncpg`** for PostgreSQL/PostGIS (only required if a live PostgreSQL server is configured).

---

## 13. Risks and Limitations

1. **API Rate Limiting & Quota Exhaustion:**
   - *Risk:* 2,500 daily requests can be exhausted if 4 cities are polled too frequently ($4 \text{ cities} \times 10 \text{ segments} \times 30 \text{ polls/hr} = 1,200 \text{ calls/hr}$).
   - *Mitigation:* Implement a minimum 120s–300s configurable collection interval with local in-memory TTL caching ($180\text{s}$) so repeated dashboard refreshes never trigger upstream API calls.
2. **Provider Discrepancies:**
   - *Risk:* TomTom and Google Maps may report differing travel times along the same corridor due to differing probe vehicle fleets.
   - *Mitigation:* The system will report provider-specific metrics with clear attribution (`source: "tomtom"` vs `source: "google_maps"`), allowing researchers to compare providers rather than averaging conflicting inputs.
3. **Network Connectivity in Evaluation Environments:**
   - *Risk:* Student evaluation rooms or offline grading without internet access.
   - *Mitigation:* Calibrated deterministic offline mock mode must be preserved for all TomTom endpoints.

---

## 14. Phase-by-Phase Implementation Roadmap

* **Phase 1: Repository Audit & Multi-City Planning (CURRENT — COMPLETED)**
  - Comprehensive inspection of all 50 modules.
  - Creation of `STAGE_7_2_REPOSITORY_AUDIT.md`.
  - Zero modifications to existing code.
* **Phase 2: TomTom API Client & Declarative City Registry**
  - Implement `tomtom_client.py`, `tomtom_flow_service.py`, `tomtom_incidents_service.py`.
  - Create declarative JSON profiles for Pune, Mumbai, Bengaluru, Delhi.
  - Unit tests: `test_tomtom_client.py`, `test_tomtom_flow.py`, `test_tomtom_incidents.py`.
* **Phase 3: Database & Multi-City Manager**
  - Implement `traffic_database.py` with 10 tables and SQLite/PostgreSQL dual-mode.
  - Implement `multi_city_manager.py` coordinating data collection across cities.
  - Unit tests: `test_traffic_database.py`, `test_multi_city_manager.py`.
* **Phase 4: Daily Traffic Analytics & CPS Signal Synthesis**
  - Implement `daily_analytics_engine.py` (average speeds, peak hours, SDI, daily summaries).
  - Connect multi-city arterial delays to CPS adaptive signal split recommendations.
  - Unit tests: `test_daily_analytics.py`.
* **Phase 5: Web Gateway & Dashboard Integration**
  - Add `/api/city/multicity/*` REST endpoints to `app.py`.
  - Add City Switcher, Incident Board, and Flow Analytics to `dashboard.html`.
* **Phase 6: Master Validation & Certification**
  - Update `run_master_validation.py` (all 17 existing suites + 6 new Stage 7.2 suites).
  - Update `check_syntax.py` and `PROJECT_REPORT.md`.

---

## 15. Testing and Acceptance Criteria

| Component | Target Acceptance Criteria |
| :--- | :--- |
| **TomTom Flow Client** | Successfully queries road speed, free-flow speed, and travel time; handles HTTP 200, 401, 403, 429; passes mock tests offline. |
| **TomTom Incidents Client** | Correctly parses incident categories (accidents, jams, closures), delay seconds, and bounding box coordinates. |
| **City Configuration** | Validates bounding boxes and segments for Pune, Mumbai, Bengaluru, Delhi; rejects invalid coordinates. |
| **Database Engine** | Creates all 10 tables cleanly; inserts observations, incidents, and daily summaries without schema conflict. |
| **Analytics Engine** | Correctly computes average speed, median speed, SDI, delay %, and identifies AM/PM peak hours. |
| **Zero Regression** | All existing 17 test suites continue to pass 100% without modification. |
| **Dashboard Integrity** | Existing dashboard layout, canvas simulation, and camera telemetry remain fully functional. |
