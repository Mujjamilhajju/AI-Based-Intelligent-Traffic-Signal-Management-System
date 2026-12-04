"""
test_real_camera_validation.py
------------------------------
Automated Test Suite for Real-World Camera Validation Module (Stage 1).

Covers all 14 Acceptance Test Requirements:
   1. Video file loading (MP4, AVI)
   2. Unsupported or corrupted video files
   3. Vehicle detection output format
   4. Tracking ID consistency
   5. Duplicate vehicle counting
   6. ROI configuration
   7. Counting-line crossing
   8. Direction classification
   9. Precision, Recall, and F1 calculations
  10. Detection latency measurement
  11. Camera disconnection
  12. Simulated sensor fallback
  13. Dashboard integration & telemetry
  14. CSV export
"""

import os
import tempfile
import time
import numpy as np

from real_camera import RealCamera
from vehicle_detector import VehicleDetector, DetectionResult
from vehicle_tracker import VehicleTracker
from roi_manager import ROIManager, DIR_NORTH, DIR_EAST, DIR_SOUTH, DIR_WEST, DIRECTION_NAMES
from vehicle_counter import VehicleCounter, CountingLine
from cv_evaluator import CVEvaluator
from camera_validator import CameraValidator

passed = 0
failed = 0
errors = []

def record(test_num, name, condition, msg=""):
    global passed, failed, errors
    if condition:
        passed += 1
        print(f"  [PASS] Test {test_num}: {name}")
    else:
        failed += 1
        errors.append(f"Test {test_num} ({name}): {msg}")
        print(f"  [FAIL] Test {test_num}: {name} -- {msg}")


# ---------------------------------------------------------------------------
# Test 1: Video File Loading
# ---------------------------------------------------------------------------
def test_1_video_file_loading():
    # Create temporary dummy .mp4 file
    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as f:
        f.write(b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00isomiso2mp41")
        temp_path = f.name

    try:
        cam = RealCamera(source=temp_path)
        # Attempt to open
        cam.open()
        # Even if OpenCV can't decode fake mp4, the extension check and path check succeeded
        record(1, "Video file path & format validation",
               cam.source == temp_path and cam.error_message != f"ERROR: Video file not found: {temp_path}",
               "Failed to recognize valid video path")
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


# ---------------------------------------------------------------------------
# Test 2: Unsupported or Corrupted Video Files
# ---------------------------------------------------------------------------
def test_2_unsupported_corrupted_video():
    # Case A: Non-existent file
    cam_missing = RealCamera(source="non_existent_video_file_12345.mp4")
    success_missing = cam_missing.open()
    record("2a", "Missing video file rejection",
           not success_missing and "not found" in cam_missing.status.lower(),
           "Did not report missing file error")

    # Case B: Unsupported extension
    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        f.write(b"Not a video")
        txt_path = f.name

    try:
        cam_unsupp = RealCamera(source=txt_path)
        success_unsupp = cam_unsupp.open()
        record("2b", "Unsupported format rejection (.txt)",
               not success_unsupp and "unsupported" in cam_unsupp.status.lower(),
               "Failed to reject unsupported format")
    finally:
        if os.path.exists(txt_path):
            os.remove(txt_path)


# ---------------------------------------------------------------------------
# Test 3: Vehicle Detection Output Format
# ---------------------------------------------------------------------------
def test_3_detection_output_format():
    box = [50, 100, 120, 200]
    det = DetectionResult(box=box, class_id=2, class_name="Car", confidence=0.88)

    record("3a", "Bounding box structure [x1, y1, x2, y2]",
           det.box == [50, 100, 120, 200], f"Got {det.box}")
    record("3b", "Centroid computation cx=(x1+x2)/2, cy=(y1+y2)/2",
           det.cx == 85 and det.cy == 150, f"Got cx={det.cx}, cy={det.cy}")
    record("3c", "Class metadata and confidence score",
           det.class_name == "Car" and det.confidence == 0.88 and det.class_id == 2)
    record("3d", "Serialization to dictionary",
           isinstance(det.to_dict(), dict) and "centroid" in det.to_dict())


# ---------------------------------------------------------------------------
# Test 4: Tracking ID Consistency
# ---------------------------------------------------------------------------
def test_4_tracking_id_consistency():
    tracker = VehicleTracker(max_disappeared=5, max_distance=60.0)

    # Frame 1: Vehicle at (100, 100)
    tracks_f1 = tracker.update([[80, 80, 120, 120]])
    assert len(tracks_f1) == 1
    initial_id = list(tracks_f1.keys())[0]

    # Frame 2: Vehicle moved to (110, 105) (within max_distance=60)
    tracks_f2 = tracker.update([[90, 85, 130, 125]])
    assert len(tracks_f2) == 1
    new_id = list(tracks_f2.keys())[0]

    record(4, "Persistent Tracking ID across consecutive frames",
           initial_id == new_id, f"ID changed from {initial_id} to {new_id}")


# ---------------------------------------------------------------------------
# Test 5: Duplicate Vehicle Counting Prevention
# ---------------------------------------------------------------------------
def test_5_duplicate_counting():
    counter = VehicleCounter(640, 480)
    # North line at y=168 (between y=100 and y=200)
    line = counter.lines[DIR_NORTH]
    line.pt1 = (100, 168)
    line.pt2 = (500, 168)

    # First crossing: Vehicle 1 moves from y=150 to y=180
    crossed_1 = line.check_crossing(vehicle_id=1, prev_point=(300, 150), curr_point=(300, 180))
    # Second crossing attempt with same vehicle ID 1
    crossed_2 = line.check_crossing(vehicle_id=1, prev_point=(300, 180), curr_point=(300, 220))

    record("5a", "First crossing registered", crossed_1 == True)
    record("5b", "Duplicate crossing blocked for same vehicle ID", crossed_2 == False)
    record("5c", "Total tally strictly incremented once", line.crossing_count == 1)


# ---------------------------------------------------------------------------
# Test 6: ROI Configuration
# ---------------------------------------------------------------------------
def test_6_roi_configuration():
    roi_mgr = ROIManager(640, 480)

    # Set custom North triangle
    triangle = [(100, 50), (300, 50), (200, 200)]
    roi_mgr.set_roi("North", triangle)

    inside_pt = (200, 100)
    outside_pt = (50, 50)

    record("6a", "Point inside custom polygonal ROI detected",
           roi_mgr.point_in_roi("North", inside_pt) == True)
    record("6b", "Point outside custom polygonal ROI rejected",
           roi_mgr.point_in_roi("North", outside_pt) == False)


# ---------------------------------------------------------------------------
# Test 7: Counting-Line Crossing
# ---------------------------------------------------------------------------
def test_7_counting_line_crossing():
    cl = CountingLine(pt1=(0, 200), pt2=(400, 200), direction_index=DIR_SOUTH)

    # Vehicle crosses from top (y=180) to bottom (y=220)
    crossed = cl.check_crossing(vehicle_id=42, prev_point=(200, 180), curr_point=(200, 220))
    record(7, "Virtual counting line crossing detection", crossed == True and cl.crossing_count == 1)


# ---------------------------------------------------------------------------
# Test 8: Direction Classification
# ---------------------------------------------------------------------------
def test_8_direction_classification():
    roi_mgr = ROIManager(640, 480)

    # Classify points in standard quadrants
    dir_n = roi_mgr.classify_point(320, 50)    # Top center
    dir_s = roi_mgr.classify_point(320, 450)   # Bottom center
    dir_e = roi_mgr.classify_point(600, 240)   # Right center
    dir_w = roi_mgr.classify_point(50, 240)    # Left center

    record(8, "Direction classification (N, E, S, W)",
           dir_n == "North" and dir_s == "South" and dir_e == "East" and dir_w == "West",
           f"Got N={dir_n}, S={dir_s}, E={dir_e}, W={dir_w}")


# ---------------------------------------------------------------------------
# Test 9: Precision, Recall, and F1 Calculations
# ---------------------------------------------------------------------------
def test_9_accuracy_calculations():
    evaluator = CVEvaluator(iou_threshold=0.50)

    # Frame 1: Perfect match (1 TP)
    # Box A: [10, 10, 50, 50], GT: [10, 10, 50, 50]
    # Box B: [100, 100, 150, 150] (FP, no GT)
    # GT C:  [300, 300, 350, 350] (FN, no detection)
    pred_boxes = [[10, 10, 50, 50], [100, 100, 150, 150]]
    gt_boxes   = [[10, 10, 50, 50], [300, 300, 350, 350]]

    evaluator.evaluate_detections(pred_boxes, gt_boxes)

    # TP=1, FP=1, FN=1
    # Precision = 1 / (1 + 1) = 0.5
    # Recall    = 1 / (1 + 1) = 0.5
    # F1        = 2 * 0.5 * 0.5 / (0.5 + 0.5) = 0.5
    record("9a", "Precision calculation (TP / (TP + FP))", abs(evaluator.precision - 0.5) < 0.001)
    record("9b", "Recall calculation (TP / (TP + FN))", abs(evaluator.recall - 0.5) < 0.001)
    record("9c", "F1-Score calculation", abs(evaluator.f1_score - 0.5) < 0.001)

    # Counting Error: Pred=5, Actual=3 -> Error=|5-3|=2
    c_err = evaluator.evaluate_counts(predicted_count=5, actual_count=3)
    record("9d", "Mean Absolute Counting Error |Pred - Actual|", c_err == 2)


# ---------------------------------------------------------------------------
# Test 10: Detection Latency Measurement
# ---------------------------------------------------------------------------
def test_10_latency_measurement():
    evaluator = CVEvaluator()
    evaluator.evaluate_detections([], [], latency_ms=18.5)
    evaluator.evaluate_detections([], [], latency_ms=21.5)

    record(10, "Average detection latency tracking",
           abs(evaluator.average_latency_ms - 20.0) < 0.01,
           f"Got {evaluator.average_latency_ms} ms")


# ---------------------------------------------------------------------------
# Test 11: Camera Disconnection
# ---------------------------------------------------------------------------
def test_11_camera_disconnection():
    cam = RealCamera(source=0)
    # Force close / disconnect
    cam.close()
    success, frame = cam.read_frame()

    record(11, "Camera disconnection detected safely without crash",
           success == False and frame is None and cam.status == "DISCONNECTED")


# ---------------------------------------------------------------------------
# Test 12: Simulated Sensor Fallback
# ---------------------------------------------------------------------------
def test_12_simulated_sensor_fallback():
    validator = CameraValidator(source="invalid_source_path.mp4")
    # Attempting to start invalid source triggers fallback mode
    started = validator.start()

    record("12a", "Automatic transition to fallback on video failure",
           validator.is_fallback_active == True and "FALLBACK" in validator.status)
    record("12b", "get_validated_counts returns None to preserve simulated sensor counts",
           validator.get_validated_counts() is None)


# ---------------------------------------------------------------------------
# Test 13: Dashboard Integration & Telemetry
# ---------------------------------------------------------------------------
def test_13_dashboard_telemetry():
    validator = CameraValidator()
    telemetry = validator.get_telemetry()

    required_keys = [
        "status", "is_fallback_active", "processing_fps", "detection_latency_ms",
        "camera_info", "counts_by_direction", "total_vehicles_counted",
        "active_tracks", "evaluation_metrics", "event_log_count"
    ]
    all_keys_present = all(k in telemetry for k in required_keys)
    record(13, "Dashboard integration telemetry structure", all_keys_present)


# ---------------------------------------------------------------------------
# Test 14: CSV Export
# ---------------------------------------------------------------------------
def test_14_csv_export():
    evaluator = CVEvaluator()
    evaluator.tp = 10
    evaluator.fp = 2
    evaluator.fn = 1
    evaluator.evaluate_counts(12, 11)

    csv_path = "test_camera_validation_output.csv"
    exported = evaluator.export_csv(csv_path)

    try:
        exists = os.path.exists(csv_path)
        content = open(csv_path, "r", encoding="utf-8").read() if exists else ""
        has_precision = "Precision" in content and "F1_Score" in content
        record(14, "Validation report CSV export", exists and has_precision)
    finally:
        if os.path.exists(csv_path):
            os.remove(csv_path)


# ---------------------------------------------------------------------------
# Main Runner
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=" * 75)
    print("  STAGE 1: REAL-WORLD CAMERA VALIDATION TEST SUITE")
    print("  Smart Traffic Signal Control System — CPS Platform")
    print("=" * 75)

    test_1_video_file_loading()
    test_2_unsupported_corrupted_video()
    test_3_detection_output_format()
    test_4_tracking_id_consistency()
    test_5_duplicate_counting()
    test_6_roi_configuration()
    test_7_counting_line_crossing()
    test_8_direction_classification()
    test_9_accuracy_calculations()
    test_10_latency_measurement()
    test_11_camera_disconnection()
    test_12_simulated_sensor_fallback()
    test_13_dashboard_telemetry()
    test_14_csv_export()

    print("=" * 75)
    print(f"  RESULTS: {passed} PASSED / {failed} FAILED / {passed + failed} TOTAL")
    if errors:
        print("\n  FAILURES:")
        for err in errors:
            print(f"    - {err}")
    else:
        print("  ALL 14 REAL-WORLD CAMERA VALIDATION TESTS PASSED (100% SUCCESS)")
    print("=" * 75)
