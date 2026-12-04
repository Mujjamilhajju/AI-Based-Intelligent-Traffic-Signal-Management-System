# AI-Based Intelligent Traffic Signal Management System

**Smart Traffic Signal Control System — Cyber-Physical Systems (CPS) & Multi-City AI Traffic Intelligence Platform**

- **Author:** Mujjamil Hajju (B.Tech Computer Science & Information Technology)
- **Domain:** Cyber-Physical Systems (CPS), Artificial Intelligence, Intelligent Transportation Systems (ITS)
- **Certification:** 31 / 31 Automated Test Suites Passing (100.0%) | 105 / 105 Modules AST Verified

---

## Overview

Urban intersections controlled by static fixed-time timers fail to adapt to sudden traffic surges, incidents, and emergency vehicles. This platform implements an end-to-end **Cyber-Physical System (CPS)** spanning real-time adaptive signal optimization, computer vision perception, multi-modal sensor fusion, real-world India traffic intelligence, 3D orbital Earth visualization, and predictive digital twin analytics.

### Key Capabilities (Stages 1–12)
- **Stages 1–2 — Computer Vision & Sensor Fusion:** Real-world video/camera vehicle detection & centroid tracking (`real_camera.py`, `cv_module.py`) fused with 12 physical sensing channels (Inductive Loop, Infrared, Ultrasonic) and calibrated confidence scoring (`sensor_fusion.py`, `confidence_scorer.py`).
- **Stages 3–6 — Adaptive Control, Safety & Arterial Green Wave:** Queue-based green split calculation with anti-starvation guards, mutual-exclusion conflict interlocks (`traffic_controller.py`), 5-phase emergency preemption (`emergency_manager.py`), pedestrian coordination (`pedestrian_manager.py`), CPS fault recovery, and multi-intersection arterial progression (`network_manager.py`).
- **Stages 7 & 7.2 — Google Maps & TomTom Multi-City Engine:** Real-time corridor delay analytics and incident monitoring across 18 Indian cities backed by a 10+ table SQLite time-series schema (`stage7_city_intelligence/`).
- **Stage 7.3 — Interactive India Traffic Map & 3D CesiumJS Globe:** National highway/incident map overlays (`india_traffic_service.py`) and an interactive 3D CesiumJS Earth globe focused on India with axial planetary drift, orbital camera bounds, pole protection, and 10 major city markers (`india_globe.js`, `india_globe_config.js`, `india_globe.css`).
- **Stages 8–12 — AI Prediction, XAI Recommendations, Simulation, Digital Twin & Security:** Multi-horizon traffic forecasting (`stage8_traffic_prediction/`), anomaly detection & Explainable AI root-cause diagnosis (`stage9_traffic_recommendation/`), counterfactual what-if simulation (`stage10_what_if_simulation/`), graph road network digital twin with time-travel replay (`stage11_digital_twin/`), and CPS intrusion detection & quarantine resilience (`stage12_cps_cybersecurity/`).
- **Unified Dual Command Center:** Synchronizes the native **Pygame Desktop Dashboard** (`main.py`, 1520x880) and **Gzip-accelerated Web Portal** (`app.py` + `dashboard.html`).

---

## Quick Start

### 1. Prerequisites
- Python **3.10+** (verified on Python **3.13.14**)
- Optional for live external map/traffic APIs: Google Maps Platform API key & TomTom Developer API key (runs cleanly in deterministic fallback/mock mode without external keys)

### 2. Installation
```bash
git clone <your-github-repo-url>
cd "AI-Based Intelligent Traffic Signal Management System"

# Create and activate virtual environment (recommended)
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

# Install core dependencies
pip install -r requirements.txt
```

*(Note: `opencv-python` and `ultralytics` in `requirements.txt` are optional; if omitted, `VisionDetector` automatically activates its built-in simulation fallback.)*

### 3. Environment Configuration
Copy `.env.template` to `.env` and add API keys if you want live Google Maps / TomTom cloud data:
```bash
copy .env.template .env   # Windows
# cp .env.template .env   # Linux/macOS
```
> **Security Note:** `.env` is excluded via `.gitignore` so credentials are never committed to Git.

---

## Running the Platform

### Web Command Center & 3D India Globe
```bash
python app.py
```
Opens automatically at **`http://127.0.0.1:8050/dashboard.html`**.

### Native Pygame Desktop Simulation (`1520x880`)
```bash
python main.py
```

### Windows Interactive Launcher
```bat
run.bat
```
Provides one-click access to the Web Portal, Desktop Simulation, Research Benchmarks, Master Validation, AST Syntax Audit, and Safe Cache Cleanup (`project_cleanup.py`).

---

## Verification & Maintenance

```bash
# 1. Verify AST syntax across all 105 Python modules
python check_syntax.py

# 2. Run the 31-suite master certification & regression harness
python run_master_validation.py

# 3. Inspect or purge Python bytecode cache safely
python project_cleanup.py --dry-run
python project_cleanup.py --cache-only
```

---

## Academic & Engineering Disclaimer

This software is an academic Cyber-Physical Systems research prototype developed for B.Tech study, simulation, and evaluation. It is **not certified for direct municipal traffic signal field actuation** without Hardware-in-the-Loop (HIL) safety certification.

---

## License

Released under the [MIT License](LICENSE).
