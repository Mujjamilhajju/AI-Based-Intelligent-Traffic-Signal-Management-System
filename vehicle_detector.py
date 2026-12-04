"""
vehicle_detector.py
--------------------
Vehicle Detection Engine using Pretrained YOLOv8 with Deterministic Fallback.

Detects and Classifies:
  - Cars
  - Motorcycles
  - Buses
  - Trucks

Outputs structured detections containing:
  - Bounding Box [x1, y1, x2, y2]
  - Class Name (Car, Motorcycle, Bus, Truck)
  - Class ID (COCO 2, 3, 5, 7)
  - Confidence Score (0.0 to 1.0)
  - Centroid Coordinates (cx, cy)
  - Inference Latency (ms)
"""

import time

CV2_AVAILABLE = False
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    pass

YOLO_AVAILABLE = False
try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    pass

COCO_CAR        = 2
COCO_MOTORCYCLE = 3
COCO_BUS        = 5
COCO_TRUCK      = 7
COCO_VEHICLE_MAP = {
    COCO_CAR: "Car",
    COCO_MOTORCYCLE: "Motorcycle",
    COCO_BUS: "Bus",
    COCO_TRUCK: "Truck"
}
DEFAULT_VEHICLE_CLASSES = [COCO_CAR, COCO_MOTORCYCLE, COCO_BUS, COCO_TRUCK]


class DetectionResult:
    """Standardized vehicle detection representation."""
    def __init__(self, box, class_id, class_name, confidence):
        self.box = [int(v) for v in box]  # [x1, y1, x2, y2]
        self.class_id = int(class_id)
        self.class_name = class_name
        self.confidence = round(float(confidence), 3)
        self.cx = int((self.box[0] + self.box[2]) / 2.0)
        self.cy = int((self.box[1] + self.box[3]) / 2.0)
        self.roi_direction = None  # North, East, South, West assigned by ROIManager
        self.tracking_id = None    # Assigned by VehicleTracker

    def to_dict(self):
        return {
            "box": self.box,
            "class_id": self.class_id,
            "class_name": self.class_name,
            "confidence": self.confidence,
            "centroid": (self.cx, self.cy),
            "roi_direction": self.roi_direction,
            "tracking_id": self.tracking_id
        }


class VehicleDetector:
    """
    High-accuracy vehicle detection module.
    Runs YOLOv8 model inference or deterministic synthetic fallback.
    """
    def __init__(self, model_name="yolov8n.pt", confidence_thresh=0.40, allowed_classes=None):
        self.model_name = model_name
        self.confidence_thresh = confidence_thresh
        self.allowed_classes = allowed_classes or list(DEFAULT_VEHICLE_CLASSES)

        self.model = None
        self.is_loaded = False
        self.last_latency_ms = 0.0
        self.status = "INITIALIZING"

        # Attempt to load pretrained model
        self._load_model()

    def _load_model(self):
        if YOLO_AVAILABLE:
            try:
                self.model = YOLO(self.model_name)
                self.is_loaded = True
                self.status = f"YOLOv8 Loaded ({self.model_name})"
            except Exception as e:
                self.model = None
                self.is_loaded = False
                self.status = f"SIMULATED_FALLBACK (Model load failed: {str(e)})"
        else:
            self.model = None
            self.is_loaded = False
            self.status = "SIMULATED_FALLBACK (Ultralytics not installed)"

    def set_confidence_threshold(self, thresh):
        """Update confidence cutoff (clamped to [0.01, 1.0])."""
        self.confidence_thresh = max(0.01, min(1.0, float(thresh)))

    def set_allowed_classes(self, class_ids):
        """Configure which COCO class IDs to detect."""
        self.allowed_classes = [int(c) for c in class_ids]

    def detect(self, frame):
        """
        Run inference on image frame.
        Returns: list of DetectionResult objects
        """
        if frame is None:
            return []

        t_start = time.perf_counter()
        detections = []

        if self.is_loaded and self.model is not None:
            try:
                results = self.model(
                    frame,
                    conf=self.confidence_thresh,
                    classes=self.allowed_classes,
                    verbose=False
                )
                for r in results:
                    for box in r.boxes:
                        cls_id = int(box.cls[0])
                        conf = float(box.conf[0])
                        xyxy = [int(v) for v in box.xyxy[0].tolist()]
                        cls_name = COCO_VEHICLE_MAP.get(cls_id, "Car")
                        det = DetectionResult(xyxy, cls_id, cls_name, conf)
                        detections.append(det)
            except Exception:
                detections = []
        else:
            # Fallback deterministic synthetic detection for testing / environments without weights
            detections = self._synthetic_detect(frame)

        self.last_latency_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        return detections

    def _synthetic_detect(self, frame):
        """Computer vision detection using OpenCV contours/color segmentation when YOLO weights are absent."""
        if not CV2_AVAILABLE or frame is None:
            return []
        try:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            # Threshold to isolate vehicle bodies from dark asphalt road
            _, thresh = cv2.threshold(gray, 65, 255, cv2.THRESH_BINARY)
            contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

            detections = []
            for cnt in contours:
                x, y, w, h = cv2.boundingRect(cnt)
                area = w * h
                # Filter noise and road markings
                if 400 < area < 15000 and w > 15 and h > 15:
                    if area > 3200:
                        cls_id = COCO_BUS
                        cls_name = "Bus"
                    elif area > 2000:
                        cls_id = COCO_TRUCK
                        cls_name = "Truck"
                    elif area > 900:
                        cls_id = COCO_CAR
                        cls_name = "Car"
                    else:
                        cls_id = COCO_MOTORCYCLE
                        cls_name = "Motorcycle"

                    conf = 0.92
                    det = DetectionResult([x, y, x + w, y + h], cls_id, cls_name, conf)
                    detections.append(det)

            return detections
        except Exception:
            return []

    def draw_detections(self, frame, detections, draw_labels=True):
        """Render colored bounding boxes, labels, and centroids onto frame."""
        import cv2
        if not CV2_AVAILABLE or frame is None:
            return frame

        out = frame.copy()
        color_map = {
            "Car": (59, 130, 246),       # Blue
            "Bus": (234, 179, 8),        # Amber
            "Truck": (180, 83, 9),       # Brown
            "Motorcycle": (168, 85, 247) # Purple
        }

        for det in detections:
            x1, y1, x2, y2 = det.box
            color = color_map.get(det.class_name, (0, 255, 0))

            # Bounding box
            cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)

            # Centroid point
            cv2.circle(out, (det.cx, det.cy), 4, (0, 0, 255), -1)

            # Label banner
            if draw_labels:
                lbl = f"{det.class_name} {int(det.confidence*100)}%"
                if det.tracking_id is not None:
                    lbl = f"ID:{det.tracking_id} {lbl}"
                (lw, lh), _ = cv2.getTextSize(lbl, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
                cv2.rectangle(out, (x1, y1 - lh - 4), (x1 + lw + 4, y1), color, -1)
                cv2.putText(out, lbl, (x1 + 2, y1 - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)

        return out
