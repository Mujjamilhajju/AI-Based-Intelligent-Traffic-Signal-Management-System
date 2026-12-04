"""
camera_validator.py
--------------------
Real-World Video Validation Workflow & Camera-to-CPS Sensor Bridge.

Integrates:
  - RealCamera (Input acquisition: MP4, AVI, Webcam)
  - VehicleDetector (YOLOv8 vehicle detection)
  - VehicleTracker (Centroid multi-object tracking)
  - ROIManager (Polygonal directional detection zones)
  - VehicleCounter (Virtual line tripwires & de-duplication)
  - CVEvaluator (Precision, Recall, F1, Counting Error, Latency, FPS)

Fault Handling & Fallback:
  - If video input fails or camera disconnects:
    1. Immediately flags camera degradation.
    2. Transparently switches to simulated sensor mode.
    3. Prevents corrupted or stale counts from reaching the traffic controller.
    4. Records the fault and recovery event in the audit log.
"""

import threading
import time
import json
import os

from real_camera import RealCamera
from vehicle_detector import VehicleDetector
from vehicle_tracker import VehicleTracker
from roi_manager import ROIManager, DIR_NORTH, DIR_EAST, DIR_SOUTH, DIR_WEST, DIRECTION_NAMES
from vehicle_counter import VehicleCounter
from cv_evaluator import CVEvaluator


class CameraValidator:
    """
    Central orchestration engine for real-world video validation.
    Runs asynchronously to preserve UI responsiveness.
    """
    def __init__(self, source=0, model_name="yolov8n.pt", confidence_thresh=0.40):
        self.camera = RealCamera(source=source)
        self.detector = VehicleDetector(model_name=model_name, confidence_thresh=confidence_thresh)
        self.tracker = VehicleTracker()
        self.roi_mgr = ROIManager()
        self.counter = VehicleCounter()
        self.evaluator = CVEvaluator()

        self.is_running = False
        self.worker_thread = None
        self.lock = threading.Lock()

        # Telemetry & Status
        self.latest_frame = None
        self.annotated_frame = None
        self.processing_fps = 0.0
        self.detection_latency_ms = 0.0
        self.status = "SIMULATED SENSOR FALLBACK (Idle)"
        self.is_fallback_active = True  # Starts in safe simulated fallback by default

        # Audit Event Log
        self.event_log = []

        # Ground-Truth Annotations dictionary: {frame_index: {"boxes": [[x1,y1,x2,y2]...], "count": int}}
        self.ground_truth = {}

    def log_event(self, event_type, details):
        entry = {
            "timestamp": time.time(),
            "time_str": time.strftime("%H:%M:%S"),
            "event": event_type,
            "details": details
        }
        self.event_log.append(entry)

    def load_ground_truth(self, annotations_or_filepath):
        """Load ground-truth annotations (dict or JSON path)."""
        with self.lock:
            if isinstance(annotations_or_filepath, str) and os.path.exists(annotations_or_filepath):
                try:
                    with open(annotations_or_filepath, "r", encoding="utf-8") as f:
                        data = json.load(f)
                    self.ground_truth = {int(k): v for k, v in data.items()}
                    self.evaluator.reset()
                    self.log_event("GROUND_TRUTH_LOADED", f"Loaded {len(self.ground_truth)} frames from file")
                    return True
                except Exception as e:
                    self.log_event("GROUND_TRUTH_ERROR", str(e))
                    return False
            elif isinstance(annotations_or_filepath, dict):
                self.ground_truth = {int(k): v for k, v in annotations_or_filepath.items()}
                self.evaluator.reset()
                self.log_event("GROUND_TRUTH_LOADED", f"Loaded {len(self.ground_truth)} frames from dict")
                return True
            return False

    def start(self, source=None):
        """Start video validation thread."""
        with self.lock:
            if source is not None:
                self.camera.source = source

            opened = self.camera.open()
            if not opened:
                self.is_fallback_active = True
                self.status = f"FALLBACK_ACTIVE: {self.camera.status}"
                self.log_event("VIDEO_OPEN_FAILED", self.camera.status)
                return False

            self.is_running = True
            self.is_fallback_active = False
            self.status = "VALIDATION_ACTIVE (Streaming Real Video)"
            self.log_event("VALIDATION_STARTED", f"Source: {self.camera.source}")

            self.worker_thread = threading.Thread(target=self._processing_loop, daemon=True)
            self.worker_thread.start()
            return True

    def stop(self):
        """Stop validation thread and return to simulated sensor fallback."""
        with self.lock:
            self.is_running = False
            self.camera.close()
            self.is_fallback_active = True
            self.status = "SIMULATED SENSOR FALLBACK (Stopped)"
            self.log_event("VALIDATION_STOPPED", "Switched to simulated sensor fallback")

    def pause(self):
        self.camera.pause()
        self.status = "VALIDATION_PAUSED"

    def resume(self):
        self.camera.resume()
        self.status = "VALIDATION_ACTIVE"

    def _processing_loop(self):
        fps_timer = time.time()
        fps_frame_count = 0

        while self.is_running:
            success, frame = self.camera.read_frame()

            if not success or frame is None:
                # Video read failure: trigger fallback immediately
                with self.lock:
                    self.is_fallback_active = True
                    self.status = f"FALLBACK_ACTIVE: {self.camera.status}"
                    self.log_event("CAMERA_FAULT", self.camera.status)
                time.sleep(0.1)
                continue

            t_start = time.perf_counter()

            # 1. Detection Step
            detections = self.detector.detect(frame)
            self.detection_latency_ms = self.detector.last_latency_ms

            # 2. Tracking Step (assigns unique IDs across frames)
            tracks = self.tracker.update(detections)

            # 3. Spatial ROI Classification
            for det in detections:
                det.roi_direction = self.roi_mgr.classify_point(det.cx, det.cy)

            # 4. Counting Line Crossings Step
            new_crossings = self.counter.update_tracks(tracks)

            # 5. Accuracy Evaluation (if ground-truth available for current frame)
            frame_idx = self.camera.frame_index
            if frame_idx in self.ground_truth:
                gt = self.ground_truth[frame_idx]
                gt_boxes = gt.get("boxes", [])
                pred_boxes = [d.box for d in detections]
                self.evaluator.evaluate_detections(pred_boxes, gt_boxes, latency_ms=self.detection_latency_ms)

                if "count" in gt:
                    self.evaluator.evaluate_counts(len(detections), gt["count"])

            # 6. Annotation Rendering (visual feedback)
            annotated = self.roi_mgr.draw_rois(frame)
            annotated = self.counter.draw_lines(annotated)
            annotated = self.detector.draw_detections(annotated, detections)

            # FPS calculation
            fps_frame_count += 1
            if time.time() - fps_timer >= 1.0:
                self.processing_fps = round(fps_frame_count / (time.time() - fps_timer), 1)
                self.evaluator.record_fps(self.processing_fps)
                fps_frame_count = 0
                fps_timer = time.time()

            with self.lock:
                self.latest_frame = frame
                self.annotated_frame = annotated
                self.is_fallback_active = False
                self.status = "LIVE VIDEO VALIDATION (Operational)"

            # Rate limit to ~30 FPS
            time.sleep(0.02)

    def get_validated_counts(self):
        """
        Returns directional vehicle counts [North, East, South, West]
        to be consumed safely by the CPS traffic controller.
        """
        with self.lock:
            if self.is_fallback_active:
                # In fallback, return None so SensorSimulator uses simulated sensor data
                return None
            return self.counter.get_counts()

    def get_telemetry(self):
        """Return comprehensive validation diagnostics for UI / API."""
        with self.lock:
            cam_info = self.camera.get_info()
            eval_summary = self.evaluator.get_summary()
            return {
                "status": self.status,
                "is_fallback_active": self.is_fallback_active,
                "processing_fps": self.processing_fps,
                "detection_latency_ms": self.detection_latency_ms,
                "camera_info": cam_info,
                "counts_by_direction": self.counter.get_counts_dict(),
                "total_vehicles_counted": self.counter.get_total_count(),
                "active_tracks": self.tracker.active_track_count,
                "evaluation_metrics": eval_summary,
                "event_log_count": len(self.event_log)
            }

    def export_report(self, csv_filename="camera_validation_results.csv", json_filename="validation_report.json"):
        """Export CSV and JSON validation summaries."""
        with self.lock:
            # CSV export
            self.evaluator.export_csv(csv_filename)

            # JSON export
            telemetry = self.get_telemetry()
            telemetry["events"] = self.event_log[-50:]  # last 50 events
            with open(json_filename, "w", encoding="utf-8") as f:
                json.dump(telemetry, f, indent=2)

            return csv_filename, json_filename


_GLOBAL_VALIDATOR = None
_GLOBAL_LOCK = threading.Lock()

def get_camera_validator():
    """Retrieve or initialize global CameraValidator singleton."""
    global _GLOBAL_VALIDATOR
    with _GLOBAL_LOCK:
        if _GLOBAL_VALIDATOR is None:
            _GLOBAL_VALIDATOR = CameraValidator()
        return _GLOBAL_VALIDATOR

