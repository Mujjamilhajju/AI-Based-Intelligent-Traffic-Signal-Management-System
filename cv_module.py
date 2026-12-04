"""
cv_module.py
------------
Computer Vision & Vehicle Tracking Module for Smart Traffic Signal Control System.
Upgrade 2 (Camera Calibration & Detection Accuracy) — Research-Grade Pipeline.

Key Capabilities:
  1. Multi-Threaded Asynchronous Architecture: Keeps Pygame UI at 60 FPS while
     processing video frames in a background daemon thread.
  2. Input Source Flexibility:
     - Recorded traffic video file (MP4/AVI).
     - Live USB/Webcam feed (Device Index 0, 1, ...).
  3. Pretrained YOLOv8 / YOLO Detection:
     - Detects and classifies Cars, Buses, Trucks, and Motorcycles.
     - Extracts bounding boxes and confidence scores.
     - Configurable confidence threshold and class filtering.
  4. Centroid Tracking for De-Duplication:
     - Assigns persistent IDs to detected vehicles across frames.
     - Computes vehicle movement vectors and prevents duplicate queue inflation.
  5. Configurable Regions of Interest (ROI):
     - 4-point polygonal ROI per approach direction (N, E, S, W).
     - Only detections within a direction's ROI are counted for that direction.
  6. Virtual Counting Lines:
     - Configurable per-direction counting lines (tripwire).
     - Line-crossing events using tracking IDs prevent duplicate counts.
  7. Queue Length Estimation:
     - Image-based estimation from detection density within approach zones.
     - Documents limitations: perspective, occlusion, lighting, no distance calibration.
  8. Detection Accuracy Metrics:
     - Precision, Recall, F1 Score, and Counting Error when ground-truth provided.
  9. Transparent Status & Telemetry:
     - Reports Live FPS, inference latency (ms), dropped frames, and data freshness.
     - Fallback flag explicitly indicates LIVE YOLO or SIMULATED SENSOR DATA.
 10. Graceful Error Handling:
     - Camera disconnection detection, frozen-frame monitoring, YOLO load failure.

LIMITATIONS & DISCLAIMERS (must be documented per project requirements):
  - Queue length estimation uses detection count within ROI zones. No perspective
    transformation or real-world distance calibration is applied. Estimates are
    proportional, not metric.
  - Occlusion (vehicles behind other vehicles) causes under-counting.
  - Poor lighting, rain, glare, and camera angle affect detection accuracy.
  - Counting-line crossing relies on centroid movement between frames; fast vehicles
    or low frame rates may cause missed crossings.
  - This module is for academic/research use and NOT certified for real-world
    traffic signal control.
"""

import threading
import time
import os
import math
import json
from collections import defaultdict

CV2_AVAILABLE = False
YOLO_AVAILABLE = False
NUMPY_AVAILABLE = False

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    pass

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    pass

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    pass

# ---------------------------------------------------------------------------
# Direction Constants
# ---------------------------------------------------------------------------
DIR_NORTH = 0
DIR_EAST  = 1
DIR_SOUTH = 2
DIR_WEST  = 3
DIRECTION_NAMES = ["North", "East", "South", "West"]

# COCO class IDs for vehicle types
COCO_CAR        = 2
COCO_MOTORCYCLE = 3
COCO_BUS        = 5
COCO_TRUCK      = 7
COCO_TYPE_MAP   = {2: "Car", 3: "Motorcycle", 5: "Bus", 7: "Truck"}

# Default allowed COCO class IDs
DEFAULT_VEHICLE_CLASSES = [COCO_CAR, COCO_MOTORCYCLE, COCO_BUS, COCO_TRUCK]


# ═══════════════════════════════════════════════════════════════════════════
# Centroid Tracker — Persistent ID Assignment Across Frames
# ═══════════════════════════════════════════════════════════════════════════
class CentroidTracker:
    """
    Tracks vehicle centroids across consecutive video frames to prevent
    duplicate counts. Uses greedy nearest-neighbour matching with a
    configurable maximum distance threshold.
    """
    def __init__(self, max_disappeared=15, max_distance=60.0):
        self.next_id = 1
        self.objects = {}        # {object_id: (cx, cy)}
        self.prev_objects = {}   # previous-frame centroids for velocity estimation
        self.disappeared = {}    # {object_id: count_of_frames_lost}
        self.max_disappeared = max_disappeared
        self.max_distance = max_distance

    def update(self, rects):
        """
        Update tracker with current frame's bounding boxes.
        Args:
            rects: list of [x1, y1, x2, y2] bounding boxes.
        Returns:
            dict of {object_id: (cx, cy)} currently tracked objects.
        """
        # Save previous positions for velocity estimation
        self.prev_objects = dict(self.objects)

        if not rects:
            for obj_id in list(self.disappeared.keys()):
                self.disappeared[obj_id] += 1
                if self.disappeared[obj_id] > self.max_disappeared:
                    self.deregister(obj_id)
            return self.objects

        input_centroids = []
        for (startX, startY, endX, endY) in rects:
            cX = int((startX + endX) / 2.0)
            cY = int((startY + endY) / 2.0)
            input_centroids.append((cX, cY))

        if not self.objects:
            for c in input_centroids:
                self.register(c)
        else:
            object_ids = list(self.objects.keys())
            object_centroids = list(self.objects.values())

            # Greedy nearest-neighbour distance matrix matching
            used_rows = set()
            used_cols = set()

            for r, obj_c in enumerate(object_centroids):
                best_dist = float('inf')
                best_col = -1
                for c_idx, inp_c in enumerate(input_centroids):
                    if c_idx in used_cols:
                        continue
                    dist = math.hypot(obj_c[0] - inp_c[0], obj_c[1] - inp_c[1])
                    if dist < best_dist and dist < self.max_distance:
                        best_dist = dist
                        best_col = c_idx

                if best_col != -1:
                    obj_id = object_ids[r]
                    self.objects[obj_id] = input_centroids[best_col]
                    self.disappeared[obj_id] = 0
                    used_rows.add(r)
                    used_cols.add(best_col)

            # Deregister objects that disappeared too long
            for r in range(len(object_centroids)):
                if r not in used_rows:
                    obj_id = object_ids[r]
                    self.disappeared[obj_id] += 1
                    if self.disappeared[obj_id] > self.max_disappeared:
                        self.deregister(obj_id)

            # Register new arrivals
            for c_idx in range(len(input_centroids)):
                if c_idx not in used_cols:
                    self.register(input_centroids[c_idx])

        return self.objects

    def register(self, centroid):
        self.objects[self.next_id] = centroid
        self.disappeared[self.next_id] = 0
        self.next_id += 1

    def deregister(self, object_id):
        del self.objects[object_id]
        del self.disappeared[object_id]
        if object_id in self.prev_objects:
            del self.prev_objects[object_id]

    def get_velocity(self, object_id):
        """Return (dx, dy) pixel displacement since last frame, or (0, 0)."""
        if object_id in self.objects and object_id in self.prev_objects:
            cx, cy = self.objects[object_id]
            px, py = self.prev_objects[object_id]
            return (cx - px, cy - py)
        return (0, 0)

    def reset(self):
        """Clear all tracked objects."""
        self.objects.clear()
        self.prev_objects.clear()
        self.disappeared.clear()
        self.next_id = 1


# ═══════════════════════════════════════════════════════════════════════════
# Counting Line — Virtual Tripwire for Line-Crossing Vehicle Counts
# ═══════════════════════════════════════════════════════════════════════════
class CountingLine:
    """
    A virtual line segment across a lane. Vehicles crossing this line
    (detected via centroid position change between frames) increment a
    per-direction counter. Uses tracking IDs to ensure each vehicle is
    counted at most once.
    """
    def __init__(self, pt1, pt2, direction_index, name=""):
        """
        Args:
            pt1: (x1, y1) start point of the line.
            pt2: (x2, y2) end point of the line.
            direction_index: 0=North, 1=East, 2=South, 3=West.
            name: Human-readable label.
        """
        self.pt1 = pt1
        self.pt2 = pt2
        self.direction_index = direction_index
        self.name = name or f"{DIRECTION_NAMES[direction_index]} Line"
        self.counted_ids = set()   # tracking IDs that already crossed
        self.cross_count = 0

    def _side_of_line(self, point):
        """
        Compute the cross product sign to determine which side of the line
        the point is on. Returns positive, negative, or zero.
        """
        x1, y1 = self.pt1
        x2, y2 = self.pt2
        px, py = point
        return (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)

    def check_crossing(self, object_id, prev_centroid, curr_centroid):
        """
        Check if object moved from one side of the line to the other.
        Returns True if a new crossing event was registered.
        """
        if object_id in self.counted_ids:
            return False
        if prev_centroid is None or curr_centroid is None:
            return False

        side_prev = self._side_of_line(prev_centroid)
        side_curr = self._side_of_line(curr_centroid)

        # Crossed if signs differ (one positive, one negative)
        if side_prev * side_curr < 0:
            self.counted_ids.add(object_id)
            self.cross_count += 1
            return True
        return False

    def reset(self):
        self.counted_ids.clear()
        self.cross_count = 0


# ═══════════════════════════════════════════════════════════════════════════
# ROI Configuration — Polygonal Region of Interest per Approach Direction
# ═══════════════════════════════════════════════════════════════════════════
class ROIConfig:
    """
    Configurable polygonal region-of-interest for each approach direction.
    Detections outside the configured ROI are ignored for that direction.
    Default: quadrant-based split of the frame.
    """
    def __init__(self, frame_width=640, frame_height=480):
        self.frame_width = frame_width
        self.frame_height = frame_height
        # Default ROI polygons (4-point rectangles covering each quadrant)
        # Format: list of (x, y) vertices defining a polygon
        self._rois = self._default_quadrant_rois(frame_width, frame_height)

    def _default_quadrant_rois(self, w, h):
        """Generate default quadrant-based ROIs matching original quadrant logic."""
        # North: top-center band
        north = [(int(w * 0.2), 0), (int(w * 0.8), 0),
                 (int(w * 0.8), int(h * 0.4)), (int(w * 0.2), int(h * 0.4))]
        # East: right band
        east = [(int(w * 0.6), int(h * 0.2)), (w, int(h * 0.2)),
                (w, int(h * 0.8)), (int(w * 0.6), int(h * 0.8))]
        # South: bottom-center band
        south = [(int(w * 0.2), int(h * 0.6)), (int(w * 0.8), int(h * 0.6)),
                 (int(w * 0.8), h), (int(w * 0.2), h)]
        # West: left band
        west = [(0, int(h * 0.2)), (int(w * 0.4), int(h * 0.2)),
                (int(w * 0.4), int(h * 0.8)), (0, int(h * 0.8))]
        return {
            DIR_NORTH: north,
            DIR_EAST:  east,
            DIR_SOUTH: south,
            DIR_WEST:  west,
        }

    def set_roi(self, direction_index, polygon):
        """
        Set a custom ROI polygon for a direction.
        Args:
            direction_index: 0-3 (N/E/S/W).
            polygon: list of (x, y) tuples (at least 3 vertices).
        """
        if len(polygon) < 3:
            raise ValueError("ROI polygon must have at least 3 vertices")
        self._rois[direction_index] = polygon

    def get_roi(self, direction_index):
        """Return the polygon vertices for a direction."""
        return self._rois.get(direction_index, [])

    def point_in_roi(self, direction_index, point):
        """
        Test if a point (x, y) is inside the ROI polygon for the given direction.
        Uses ray-casting algorithm (works for convex and concave polygons).
        """
        polygon = self._rois.get(direction_index)
        if not polygon or len(polygon) < 3:
            return False
        return self._point_in_polygon(point, polygon)

    def classify_point(self, x, y):
        """
        Return the direction index (0-3) whose ROI contains the point,
        or None if no ROI matches. First match wins (ROIs may overlap).
        """
        for d in range(4):
            if self.point_in_roi(d, (x, y)):
                return d
        return None

    @staticmethod
    def _point_in_polygon(point, polygon):
        """Ray-casting point-in-polygon test."""
        x, y = point
        n = len(polygon)
        inside = False
        j = n - 1
        for i in range(n):
            xi, yi = polygon[i]
            xj, yj = polygon[j]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
                inside = not inside
            j = i
        return inside

    def update_frame_size(self, w, h):
        """Recalculate default ROIs if frame size changes."""
        if w != self.frame_width or h != self.frame_height:
            self.frame_width = w
            self.frame_height = h
            self._rois = self._default_quadrant_rois(w, h)


# ═══════════════════════════════════════════════════════════════════════════
# Detection Accuracy Metrics Calculator
# ═══════════════════════════════════════════════════════════════════════════
class DetectionAccuracyMetrics:
    """
    Computes detection accuracy metrics when ground-truth annotations are
    provided. Designed for research-grade validation.

    Metrics:
      - Precision = TP / (TP + FP)
      - Recall    = TP / (TP + FN)
      - F1 Score  = 2 * Precision * Recall / (Precision + Recall)
      - Counting Error = |predicted_count - actual_count| / actual_count

    LIMITATIONS:
      - Detection accuracy (bounding-box overlap) and queue-estimation accuracy
        (vehicle count per lane) are separate measurements and should not be
        conflated.
      - IoU-based matching for TP/FP/FN requires aligned bounding-box annotations.
    """

    def __init__(self, iou_threshold=0.5):
        self.iou_threshold = iou_threshold
        self.tp = 0
        self.fp = 0
        self.fn = 0
        self.total_predicted = 0
        self.total_actual = 0

    def reset(self):
        self.tp = 0
        self.fp = 0
        self.fn = 0
        self.total_predicted = 0
        self.total_actual = 0

    @staticmethod
    def compute_iou(box_a, box_b):
        """
        Compute Intersection over Union between two boxes [x1, y1, x2, y2].
        """
        x1 = max(box_a[0], box_b[0])
        y1 = max(box_a[1], box_b[1])
        x2 = min(box_a[2], box_b[2])
        y2 = min(box_a[3], box_b[3])

        inter = max(0, x2 - x1) * max(0, y2 - y1)
        area_a = max(0, box_a[2] - box_a[0]) * max(0, box_a[3] - box_a[1])
        area_b = max(0, box_b[2] - box_b[0]) * max(0, box_b[3] - box_b[1])
        union = area_a + area_b - inter

        if union == 0:
            return 0.0
        return inter / union

    def evaluate_frame(self, predicted_boxes, ground_truth_boxes):
        """
        Match predictions to ground truth using IoU, then accumulate TP/FP/FN.

        Args:
            predicted_boxes: list of [x1, y1, x2, y2]
            ground_truth_boxes: list of [x1, y1, x2, y2]
        """
        self.total_predicted += len(predicted_boxes)
        self.total_actual += len(ground_truth_boxes)

        matched_gt = set()
        frame_tp = 0

        for pred in predicted_boxes:
            best_iou = 0.0
            best_gt_idx = -1
            for gt_idx, gt in enumerate(ground_truth_boxes):
                if gt_idx in matched_gt:
                    continue
                iou = self.compute_iou(pred, gt)
                if iou > best_iou:
                    best_iou = iou
                    best_gt_idx = gt_idx

            if best_iou >= self.iou_threshold and best_gt_idx >= 0:
                frame_tp += 1
                matched_gt.add(best_gt_idx)

        frame_fp = len(predicted_boxes) - frame_tp
        frame_fn = len(ground_truth_boxes) - frame_tp

        self.tp += frame_tp
        self.fp += frame_fp
        self.fn += frame_fn

    @property
    def precision(self):
        denom = self.tp + self.fp
        return self.tp / denom if denom > 0 else 0.0

    @property
    def recall(self):
        denom = self.tp + self.fn
        return self.tp / denom if denom > 0 else 0.0

    @property
    def f1_score(self):
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) > 0 else 0.0

    @property
    def counting_error(self):
        """Absolute counting error as a fraction of ground truth."""
        if self.total_actual == 0:
            return 0.0 if self.total_predicted == 0 else float('inf')
        return abs(self.total_predicted - self.total_actual) / self.total_actual

    def summary(self):
        return {
            "tp": self.tp,
            "fp": self.fp,
            "fn": self.fn,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1_score": round(self.f1_score, 4),
            "counting_error": round(self.counting_error, 4),
            "total_predicted": self.total_predicted,
            "total_actual": self.total_actual,
        }


# ═══════════════════════════════════════════════════════════════════════════
# Vision Detector — Main Pipeline
# ═══════════════════════════════════════════════════════════════════════════
class VisionDetector:
    """
    Enterprise Computer Vision Processing Unit.
    Manages live camera capture, YOLO inference, ROI-based directional counting,
    counting-line crossings, and simulated sensor fallback.
    """
    def __init__(self, source=0, model_name="yolov8n.pt", confidence_thresh=0.40,
                 vehicle_classes=None):
        self.source = source
        self.model_name = model_name
        self.confidence_thresh = confidence_thresh
        self.vehicle_classes = vehicle_classes or list(DEFAULT_VEHICLE_CLASSES)

        self.enabled = False
        self.running = False
        self.thread = None

        self.model = None
        self.cap = None
        self.tracker = CentroidTracker()

        # ROI Configuration (initialized with default frame size; updated on first frame)
        self.roi_config = ROIConfig(frame_width=640, frame_height=480)
        self._roi_initialized = False

        # Counting Lines (user-configurable per direction)
        self.counting_lines = []  # list of CountingLine objects

        # Detection Accuracy Metrics (active when ground truth is loaded)
        self.accuracy_metrics = DetectionAccuracyMetrics()
        self._ground_truth = {}  # {frame_number: [list of [x1,y1,x2,y2]]}
        self._current_frame_number = 0

        # Telemetry & Performance
        self.lock = threading.Lock()
        self.latest_frame = None
        self.fps = 0.0
        self.latency_ms = 0.0
        self.last_freshness_timestamp = time.time()
        self.status = "SIMULATED SENSOR DATA ACTIVE"

        # Dropped frames & frozen-frame detection
        self.total_frames_read = 0
        self.total_frames_processed = 0
        self.dropped_frames = 0
        self._last_frame_hash = None
        self._frozen_frame_count = 0
        self.frozen_frame_threshold = 30  # frames before declaring frozen
        self.is_frozen = False

        # Camera disconnection flag
        self.camera_disconnected = False

        # Output counts per approach quadrant
        self.detection_counts = {
            "North": {"Car": 0, "Bus": 0, "Truck": 0, "Motorcycle": 0, "total": 0},
            "East":  {"Car": 0, "Bus": 0, "Truck": 0, "Motorcycle": 0, "total": 0},
            "South": {"Car": 0, "Bus": 0, "Truck": 0, "Motorcycle": 0, "total": 0},
            "West":  {"Car": 0, "Bus": 0, "Truck": 0, "Motorcycle": 0, "total": 0},
        }

        # Counting-line crossing counts per direction
        self.line_cross_counts = [0, 0, 0, 0]  # [N, E, S, W]

        # Queue length estimates per direction (image-based heuristic)
        self.queue_estimates = [0, 0, 0, 0]

        self.detections_list = []  # [(box, class_name, confidence, quadrant_name)]

    # -------------------------------------------------------------------
    # Configuration API
    # -------------------------------------------------------------------

    def set_confidence_threshold(self, thresh):
        """Update the YOLO confidence threshold (0.0 - 1.0)."""
        self.confidence_thresh = max(0.01, min(1.0, thresh))

    def set_vehicle_classes(self, coco_class_ids):
        """Set which COCO class IDs to detect (e.g., [2, 5, 7])."""
        self.vehicle_classes = list(coco_class_ids)

    def set_roi(self, direction_index, polygon):
        """Set a custom polygonal ROI for a direction."""
        self.roi_config.set_roi(direction_index, polygon)

    def add_counting_line(self, pt1, pt2, direction_index, name=""):
        """Add a virtual counting line for a direction."""
        cl = CountingLine(pt1, pt2, direction_index, name)
        self.counting_lines.append(cl)
        return cl

    def clear_counting_lines(self):
        """Remove all counting lines."""
        self.counting_lines.clear()

    def load_ground_truth(self, annotations):
        """
        Load ground-truth annotations for detection accuracy evaluation.
        Args:
            annotations: dict mapping frame_number (int) to list of [x1,y1,x2,y2].
        """
        self._ground_truth = dict(annotations)
        self.accuracy_metrics.reset()

    def load_ground_truth_json(self, filepath):
        """Load ground-truth from a JSON file. Keys are frame numbers (as strings)."""
        try:
            with open(filepath, 'r') as f:
                raw = json.load(f)
            self._ground_truth = {int(k): v for k, v in raw.items()}
            self.accuracy_metrics.reset()
            return True
        except Exception as e:
            print(f"[CV Warning] Failed to load ground truth: {e}")
            return False

    # -------------------------------------------------------------------
    # Default Counting Lines Factory
    # -------------------------------------------------------------------

    def setup_default_counting_lines(self, frame_width, frame_height):
        """
        Create default horizontal/vertical counting lines at the midpoint
        of each approach ROI.
        """
        self.clear_counting_lines()
        w, h = frame_width, frame_height

        # North approach: horizontal line at y = 35% of frame height
        self.add_counting_line(
            (int(w * 0.25), int(h * 0.35)),
            (int(w * 0.75), int(h * 0.35)),
            DIR_NORTH, "North Counting Line"
        )
        # South approach: horizontal line at y = 65% of frame height
        self.add_counting_line(
            (int(w * 0.25), int(h * 0.65)),
            (int(w * 0.75), int(h * 0.65)),
            DIR_SOUTH, "South Counting Line"
        )
        # East approach: vertical line at x = 65% of frame width
        self.add_counting_line(
            (int(w * 0.65), int(h * 0.2)),
            (int(w * 0.65), int(h * 0.8)),
            DIR_EAST, "East Counting Line"
        )
        # West approach: vertical line at x = 35% of frame width
        self.add_counting_line(
            (int(w * 0.35), int(h * 0.2)),
            (int(w * 0.35), int(h * 0.8)),
            DIR_WEST, "West Counting Line"
        )

    # -------------------------------------------------------------------
    # Start / Stop
    # -------------------------------------------------------------------

    def start(self, source=None):
        """Start background vision thread."""
        if source is not None:
            self.source = source

        if not CV2_AVAILABLE:
            self.status = "SIMULATED SENSOR DATA (OpenCV not installed)"
            print(f"[CV Warning] {self.status}")
            return False

        self.enabled = True
        self.running = True
        self.camera_disconnected = False
        self.is_frozen = False
        self._frozen_frame_count = 0
        self.dropped_frames = 0
        self.total_frames_read = 0
        self.total_frames_processed = 0
        self._current_frame_number = 0
        self.thread = threading.Thread(target=self._worker_loop, daemon=True)
        self.thread.start()
        return True

    def stop(self):
        """Stop background vision thread."""
        self.running = False
        self.enabled = False
        if self.cap:
            try:
                self.cap.release()
            except Exception:
                pass
        self.status = "SIMULATED SENSOR DATA ACTIVE"

    # -------------------------------------------------------------------
    # Worker Thread — Main Processing Loop
    # -------------------------------------------------------------------

    def _worker_loop(self):
        self.status = "INITIALIZING VIDEO CAPTURE..."
        try:
            self.cap = cv2.VideoCapture(self.source)
        except Exception as e:
            self.status = f"SIMULATED SENSOR DATA (Capture Failed: {e})"
            self.camera_disconnected = True
            self.running = False
            return

        if not self.cap or not self.cap.isOpened():
            self.status = "SIMULATED SENSOR DATA (Camera Disconnected)"
            self.camera_disconnected = True
            self.running = False
            return

        # Load YOLO model
        if YOLO_AVAILABLE:
            try:
                self.model = YOLO(self.model_name)
                self.status = "LIVE YOLO DETECTING (Real Camera Input)"
            except Exception as e:
                self.status = f"SIMULATED SENSOR DATA (YOLO load error: {e})"
                self.model = None
        else:
            self.status = "SIMULATED SENSOR DATA (Ultralytics not installed)"

        last_fps_time = time.time()
        frames_count = 0

        while self.running:
            if not self.cap or not self.cap.isOpened():
                self.camera_disconnected = True
                self.status = "SIMULATED SENSOR DATA (Camera Disconnected)"
                time.sleep(0.5)
                continue

            t_start = time.time()
            ret, frame = self.cap.read()
            self.total_frames_read += 1

            if not ret:
                # For video files: loop back
                if isinstance(self.source, str) and os.path.exists(self.source):
                    self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    self._current_frame_number = 0
                    continue
                # For live camera: possible disconnection
                self.dropped_frames += 1
                if self.dropped_frames > 30:
                    self.camera_disconnected = True
                    self.status = "SIMULATED SENSOR DATA (Camera Disconnected)"
                time.sleep(0.1)
                continue

            # Reset disconnection flag on successful read
            self.camera_disconnected = False
            self._current_frame_number += 1

            h, w = frame.shape[:2]

            # Initialize ROI on first frame with actual dimensions
            if not self._roi_initialized:
                self.roi_config.update_frame_size(w, h)
                if not self.counting_lines:
                    self.setup_default_counting_lines(w, h)
                self._roi_initialized = True

            # Frozen-frame detection (simple pixel hash comparison)
            frame_hash = self._compute_frame_hash(frame)
            if frame_hash == self._last_frame_hash:
                self._frozen_frame_count += 1
                if self._frozen_frame_count >= self.frozen_frame_threshold:
                    self.is_frozen = True
                    self.status = "WARNING: Frozen camera feed detected"
            else:
                self._frozen_frame_count = 0
                self.is_frozen = False
            self._last_frame_hash = frame_hash

            # --- Run YOLO Detection ---
            counts = {
                "North": {"Car": 0, "Bus": 0, "Truck": 0, "Motorcycle": 0, "total": 0},
                "East":  {"Car": 0, "Bus": 0, "Truck": 0, "Motorcycle": 0, "total": 0},
                "South": {"Car": 0, "Bus": 0, "Truck": 0, "Motorcycle": 0, "total": 0},
                "West":  {"Car": 0, "Bus": 0, "Truck": 0, "Motorcycle": 0, "total": 0},
            }
            detections = []
            boxes_for_tracker = []
            predicted_boxes = []

            if self.model:
                try:
                    results = self.model(
                        frame,
                        conf=self.confidence_thresh,
                        classes=self.vehicle_classes,
                        verbose=False
                    )
                    for r in results:
                        for box in r.boxes:
                            cls_id = int(box.cls[0])
                            conf = float(box.conf[0])
                            xyxy = [int(v) for v in box.xyxy[0].tolist()]

                            vtype = COCO_TYPE_MAP.get(cls_id, "Car")

                            # Centroid for ROI classification
                            bx = (xyxy[0] + xyxy[2]) / 2.0
                            by = (xyxy[1] + xyxy[3]) / 2.0

                            # Use ROI-based classification
                            quadrant_idx = self.roi_config.classify_point(bx, by)
                            if quadrant_idx is None:
                                # Fallback to original quadrant heuristic
                                if by < h * 0.4:
                                    quadrant_idx = DIR_NORTH
                                elif by > h * 0.6:
                                    quadrant_idx = DIR_SOUTH
                                elif bx > w * 0.6:
                                    quadrant_idx = DIR_EAST
                                else:
                                    quadrant_idx = DIR_WEST

                            quadrant_name = DIRECTION_NAMES[quadrant_idx]
                            counts[quadrant_name][vtype] += 1
                            counts[quadrant_name]["total"] += 1
                            detections.append((xyxy, vtype, conf, quadrant_name))
                            boxes_for_tracker.append(xyxy)
                            predicted_boxes.append(xyxy)

                    # Update centroid tracking
                    self.tracker.update(boxes_for_tracker)

                    # Check counting-line crossings
                    for cl in self.counting_lines:
                        for obj_id in list(self.tracker.objects.keys()):
                            curr = self.tracker.objects.get(obj_id)
                            prev = self.tracker.prev_objects.get(obj_id)
                            if prev and curr:
                                cl.check_crossing(obj_id, prev, curr)

                    # Evaluate detection accuracy if ground truth exists for this frame
                    if self._current_frame_number in self._ground_truth:
                        gt_boxes = self._ground_truth[self._current_frame_number]
                        self.accuracy_metrics.evaluate_frame(predicted_boxes, gt_boxes)

                except Exception as e:
                    self.dropped_frames += 1

            self.total_frames_processed += 1

            # Queue length estimation (image-based heuristic)
            # Estimate: count of detected vehicles in each ROI zone
            # NOTE: This is NOT a metric distance estimate. See docstring limitations.
            q_est = [
                counts["North"]["total"],
                counts["East"]["total"],
                counts["South"]["total"],
                counts["West"]["total"],
            ]

            # Counting-line cross counts
            lc_counts = [0, 0, 0, 0]
            for cl in self.counting_lines:
                lc_counts[cl.direction_index] += cl.cross_count

            # Performance telemetry
            self.latency_ms = round((time.time() - t_start) * 1000.0, 1)
            frames_count += 1
            if time.time() - last_fps_time >= 1.0:
                self.fps = round(frames_count / (time.time() - last_fps_time), 1)
                frames_count = 0
                last_fps_time = time.time()

            with self.lock:
                self.detection_counts = counts
                self.detections_list = detections
                self.latest_frame = frame
                self.last_freshness_timestamp = time.time()
                self.queue_estimates = q_est
                self.line_cross_counts = list(lc_counts)

            time.sleep(0.03)  # ~30 FPS limit for CV thread

    # -------------------------------------------------------------------
    # Frame Hash for Frozen Detection
    # -------------------------------------------------------------------

    @staticmethod
    def _compute_frame_hash(frame):
        """Quick perceptual hash: downsample → grayscale → sum pixels."""
        try:
            small = cv2.resize(frame, (16, 16))
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            return int(gray.sum())
        except Exception:
            return None

    # -------------------------------------------------------------------
    # Public Query API
    # -------------------------------------------------------------------

    def get_queue_estimates(self):
        """Return directional vehicle counts [North, East, South, West]."""
        with self.lock:
            return list(self.queue_estimates)

    def get_line_cross_counts(self):
        """Return per-direction counting-line crossing counts [N, E, S, W]."""
        with self.lock:
            return list(self.line_cross_counts)

    def get_detection_counts(self):
        """Return full detection counts dictionary."""
        with self.lock:
            return dict(self.detection_counts)

    def get_performance_info(self):
        """Return performance telemetry dictionary."""
        is_sim = not (self.enabled and self.model is not None and self.running)
        freshness = round(time.time() - self.last_freshness_timestamp, 1)
        return {
            "status": self.status,
            "fps": self.fps,
            "latency_ms": self.latency_ms,
            "freshness_sec": freshness,
            "is_simulated": is_sim,
            "dropped_frames": self.dropped_frames,
            "total_frames_read": self.total_frames_read,
            "total_frames_processed": self.total_frames_processed,
            "camera_disconnected": self.camera_disconnected,
            "is_frozen": self.is_frozen,
        }

    def get_accuracy_report(self):
        """
        Return detection accuracy metrics (only meaningful when ground-truth
        annotations have been loaded and evaluated).
        """
        return self.accuracy_metrics.summary()

    def get_counting_line_info(self):
        """Return info about all configured counting lines."""
        return [
            {
                "name": cl.name,
                "direction": DIRECTION_NAMES[cl.direction_index],
                "cross_count": cl.cross_count,
                "unique_vehicles": len(cl.counted_ids),
                "pt1": cl.pt1,
                "pt2": cl.pt2,
            }
            for cl in self.counting_lines
        ]

    def reset_counters(self):
        """Reset all counting lines and accuracy metrics."""
        for cl in self.counting_lines:
            cl.reset()
        self.accuracy_metrics.reset()
        self.tracker.reset()
        self.line_cross_counts = [0, 0, 0, 0]
        self._current_frame_number = 0
