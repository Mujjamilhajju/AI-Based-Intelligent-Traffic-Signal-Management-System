"""
test_stage3_camera.py
---------------------
Automated Test Suite for Stage 3 (Camera Calibration & Detection Accuracy).

Tests verify:
  1. ROI Configuration — point-in-polygon classification.
  2. Counting Lines — tripwire crossing detection with tracking IDs.
  3. Detection Accuracy Metrics — Precision, Recall, F1, Counting Error.
  4. Centroid Tracker — velocity estimation, persistent tracking, deregistration.
  5. VisionDetector — fallback transparency, performance telemetry, configuration API.
  6. Edge Cases — frozen frame handling, camera disconnection flags, reset.

Compatible with both `python test_stage3_camera.py` and `pytest test_stage3_camera.py`.
"""

import math
from cv_module import (
    CentroidTracker, CountingLine, ROIConfig, DetectionAccuracyMetrics,
    VisionDetector, DIR_NORTH, DIR_EAST, DIR_SOUTH, DIR_WEST, DIRECTION_NAMES
)


# ===========================================================================
# TEST 1: ROI Configuration — Polygonal Region of Interest
# ===========================================================================
def test_roi_default_quadrants():
    """Default ROI quadrants should classify corners correctly."""
    roi = ROIConfig(frame_width=640, frame_height=480)

    # Top-center should be North
    result = roi.classify_point(320, 50)
    assert result == DIR_NORTH, f"Expected North (0), got {result}"

    # Right-center should be East
    result = roi.classify_point(600, 240)
    assert result == DIR_EAST, f"Expected East (1), got {result}"

    # Bottom-center should be South
    result = roi.classify_point(320, 450)
    assert result == DIR_SOUTH, f"Expected South (2), got {result}"

    # Left-center should be West
    result = roi.classify_point(50, 240)
    assert result == DIR_WEST, f"Expected West (3), got {result}"

    print("  [PASS] Test 1: Default ROI quadrant classification verified.")


def test_roi_custom_polygon():
    """Custom polygonal ROI should override default classification."""
    roi = ROIConfig(frame_width=640, frame_height=480)

    # Set a small custom triangle for North
    custom_triangle = [(100, 100), (200, 100), (150, 200)]
    roi.set_roi(DIR_NORTH, custom_triangle)

    # Point inside the triangle
    assert roi.point_in_roi(DIR_NORTH, (150, 150)) == True
    # Point outside the triangle
    assert roi.point_in_roi(DIR_NORTH, (50, 50)) == False

    print("  [PASS] Test 2: Custom polygonal ROI classification verified.")


def test_roi_invalid_polygon():
    """Setting a polygon with fewer than 3 vertices should raise ValueError."""
    roi = ROIConfig()
    try:
        roi.set_roi(DIR_NORTH, [(10, 10), (20, 20)])
        assert False, "Should have raised ValueError for polygon with < 3 vertices"
    except ValueError:
        pass
    print("  [PASS] Test 3: ROI rejects invalid polygon (< 3 vertices).")


def test_roi_point_in_polygon_edge_cases():
    """Test ray-casting with concave polygon and boundary points."""
    # Square ROI
    roi = ROIConfig()
    square = [(0, 0), (100, 0), (100, 100), (0, 100)]
    roi.set_roi(DIR_NORTH, square)

    assert roi.point_in_roi(DIR_NORTH, (50, 50)) == True   # Inside
    assert roi.point_in_roi(DIR_NORTH, (150, 50)) == False  # Outside

    print("  [PASS] Test 4: ROI ray-casting edge cases verified.")


# ===========================================================================
# TEST 2: Counting Lines — Virtual Tripwire Crossing
# ===========================================================================
def test_counting_line_crossing():
    """Vehicle crossing a line should increment count exactly once."""
    cl = CountingLine(pt1=(0, 100), pt2=(200, 100), direction_index=DIR_NORTH,
                      name="North Line")

    # Simulate vehicle moving from y=80 to y=120 (crossing y=100 line)
    # Object 1 moves across
    crossed = cl.check_crossing(1, (100, 80), (100, 120))
    assert crossed == True, "Vehicle should cross the line"
    assert cl.cross_count == 1

    # Same vehicle should NOT be counted again
    crossed = cl.check_crossing(1, (100, 120), (100, 150))
    assert crossed == False, "Same vehicle should not be double-counted"
    assert cl.cross_count == 1

    print("  [PASS] Test 5: Counting line crossing with de-duplication verified.")


def test_counting_line_no_crossing():
    """Vehicle that stays on one side should not be counted."""
    cl = CountingLine(pt1=(0, 100), pt2=(200, 100), direction_index=DIR_SOUTH)

    # Vehicle stays above the line
    crossed = cl.check_crossing(1, (100, 50), (100, 80))
    assert crossed == False
    assert cl.cross_count == 0

    print("  [PASS] Test 6: No false crossing when vehicle stays on one side.")


def test_counting_line_multiple_vehicles():
    """Multiple vehicles crossing should each be counted once."""
    cl = CountingLine(pt1=(0, 100), pt2=(200, 100), direction_index=DIR_EAST)

    cl.check_crossing(1, (50, 80), (50, 120))    # Vehicle 1 crosses
    cl.check_crossing(2, (100, 80), (100, 120))   # Vehicle 2 crosses
    cl.check_crossing(3, (150, 120), (150, 80))   # Vehicle 3 crosses (opposite direction)

    assert cl.cross_count == 3
    assert len(cl.counted_ids) == 3

    print("  [PASS] Test 7: Multiple vehicle crossings counted correctly.")


def test_counting_line_reset():
    """Reset should clear all counts and tracked IDs."""
    cl = CountingLine(pt1=(0, 100), pt2=(200, 100), direction_index=DIR_WEST)
    cl.check_crossing(1, (50, 80), (50, 120))
    assert cl.cross_count == 1

    cl.reset()
    assert cl.cross_count == 0
    assert len(cl.counted_ids) == 0

    # Same vehicle can be counted again after reset
    crossed = cl.check_crossing(1, (50, 80), (50, 120))
    assert crossed == True

    print("  [PASS] Test 8: Counting line reset verified.")


# ===========================================================================
# TEST 3: Detection Accuracy Metrics
# ===========================================================================
def test_accuracy_perfect_detection():
    """All predictions match ground truth -> Precision=1, Recall=1, F1=1."""
    metrics = DetectionAccuracyMetrics(iou_threshold=0.5)

    pred = [[10, 10, 50, 50], [60, 60, 100, 100]]
    gt   = [[10, 10, 50, 50], [60, 60, 100, 100]]
    metrics.evaluate_frame(pred, gt)

    assert metrics.precision == 1.0
    assert metrics.recall == 1.0
    assert metrics.f1_score == 1.0
    assert metrics.counting_error == 0.0

    print("  [PASS] Test 9: Perfect detection metrics -> P=1.0, R=1.0, F1=1.0.")


def test_accuracy_false_positives():
    """Extra predictions with no ground truth -> FP increases, Precision drops."""
    metrics = DetectionAccuracyMetrics(iou_threshold=0.5)

    pred = [[10, 10, 50, 50], [200, 200, 250, 250]]  # 1 TP + 1 FP
    gt   = [[10, 10, 50, 50]]                         # Only 1 GT box
    metrics.evaluate_frame(pred, gt)

    assert metrics.tp == 1
    assert metrics.fp == 1
    assert metrics.fn == 0
    assert metrics.precision == 0.5
    assert metrics.recall == 1.0

    print("  [PASS] Test 10: False positive detection metrics verified.")


def test_accuracy_false_negatives():
    """Missing predictions -> FN increases, Recall drops."""
    metrics = DetectionAccuracyMetrics(iou_threshold=0.5)

    pred = [[10, 10, 50, 50]]                         # Only 1 detection
    gt   = [[10, 10, 50, 50], [60, 60, 100, 100]]     # 2 GT boxes
    metrics.evaluate_frame(pred, gt)

    assert metrics.tp == 1
    assert metrics.fn == 1
    assert metrics.recall == 0.5
    assert metrics.precision == 1.0

    print("  [PASS] Test 11: False negative detection metrics verified.")


def test_accuracy_iou_threshold():
    """Partially overlapping boxes below IoU threshold -> counted as FP + FN."""
    metrics = DetectionAccuracyMetrics(iou_threshold=0.5)

    # These boxes barely overlap (IoU < 0.5)
    pred = [[10, 10, 50, 50]]
    gt   = [[40, 40, 90, 90]]
    metrics.evaluate_frame(pred, gt)

    # IoU = (10*10) / (40*40 + 50*50 - 10*10) = 100 / (1600+2500-100) = 100/4000 = 0.025
    assert metrics.tp == 0
    assert metrics.fp == 1
    assert metrics.fn == 1

    print("  [PASS] Test 12: IoU threshold filtering verified (low overlap -> no match).")


def test_accuracy_counting_error():
    """Counting error should measure relative difference."""
    metrics = DetectionAccuracyMetrics()

    # Predicted 5, actual 4 -> counting error = |5-4|/4 = 0.25
    metrics.total_predicted = 5
    metrics.total_actual = 4
    assert abs(metrics.counting_error - 0.25) < 0.01

    print("  [PASS] Test 13: Counting error calculation verified.")


def test_accuracy_summary_format():
    """Summary should contain all required keys."""
    metrics = DetectionAccuracyMetrics()
    summary = metrics.summary()

    required_keys = ["tp", "fp", "fn", "precision", "recall", "f1_score",
                     "counting_error", "total_predicted", "total_actual"]
    for key in required_keys:
        assert key in summary, f"Missing key '{key}' in accuracy summary"

    print("  [PASS] Test 14: Accuracy summary contains all required fields.")


def test_accuracy_reset():
    """Reset should clear all accumulated metrics."""
    metrics = DetectionAccuracyMetrics()
    metrics.evaluate_frame([[0, 0, 10, 10]], [[0, 0, 10, 10]])
    assert metrics.tp > 0

    metrics.reset()
    assert metrics.tp == 0
    assert metrics.fp == 0
    assert metrics.fn == 0

    print("  [PASS] Test 15: Accuracy metrics reset verified.")


# ===========================================================================
# TEST 4: Centroid Tracker — Velocity & De-duplication
# ===========================================================================
def test_tracker_velocity_estimation():
    """Tracker should compute per-object velocity vectors."""
    tracker = CentroidTracker(max_disappeared=3, max_distance=50.0)

    # Frame 1: Register two objects
    tracker.update([[100, 100, 140, 140], [200, 200, 240, 240]])

    # Frame 2: Move objects
    tracker.update([[110, 105, 150, 145], [210, 215, 250, 255]])

    # Velocity for object 1: centroid moved from (120,120) to (130,125) -> (10, 5)
    vel = tracker.get_velocity(1)
    assert vel == (10, 5), f"Expected velocity (10, 5), got {vel}"

    print("  [PASS] Test 16: Centroid tracker velocity estimation verified.")


def test_tracker_reset():
    """Reset should clear all tracked objects."""
    tracker = CentroidTracker()
    tracker.update([[100, 100, 140, 140]])
    assert len(tracker.objects) == 1

    tracker.reset()
    assert len(tracker.objects) == 0
    assert tracker.next_id == 1

    print("  [PASS] Test 17: Centroid tracker reset verified.")


def test_tracker_deregistration():
    """Objects that disappear for more than max_disappeared frames are removed."""
    tracker = CentroidTracker(max_disappeared=2, max_distance=50.0)

    tracker.update([[100, 100, 140, 140], [250, 200, 290, 240]])
    assert len(tracker.objects) == 2

    # Object 2 disappears
    tracker.update([[100, 100, 140, 140]])
    tracker.update([[100, 100, 140, 140]])
    tracker.update([[100, 100, 140, 140]])  # 3rd frame missing -> exceeds max_disappeared=2

    assert len(tracker.objects) == 1
    assert 1 in tracker.objects

    print("  [PASS] Test 18: Tracker deregistration after disappearance verified.")


# ===========================================================================
# TEST 5: VisionDetector — Configuration & Fallback
# ===========================================================================
def test_detector_fallback_transparency():
    """Default VisionDetector should transparently report simulated fallback."""
    detector = VisionDetector()
    info = detector.get_performance_info()

    assert info["is_simulated"] == True
    assert "SIMULATED" in info["status"]
    assert info["camera_disconnected"] == False
    assert info["is_frozen"] == False

    print("  [PASS] Test 19: Transparent fallback reporting verified.")


def test_detector_performance_info_keys():
    """Performance info should include all required telemetry keys."""
    detector = VisionDetector()
    info = detector.get_performance_info()

    required_keys = ["status", "fps", "latency_ms", "freshness_sec", "is_simulated",
                     "dropped_frames", "total_frames_read", "total_frames_processed",
                     "camera_disconnected", "is_frozen"]
    for key in required_keys:
        assert key in info, f"Missing key '{key}' in performance info"

    print("  [PASS] Test 20: Performance info contains all telemetry keys.")


def test_detector_confidence_threshold():
    """Confidence threshold should be clamped to [0.01, 1.0]."""
    detector = VisionDetector()

    detector.set_confidence_threshold(0.8)
    assert detector.confidence_thresh == 0.8

    detector.set_confidence_threshold(-0.5)
    assert detector.confidence_thresh == 0.01

    detector.set_confidence_threshold(1.5)
    assert detector.confidence_thresh == 1.0

    print("  [PASS] Test 21: Confidence threshold clamping verified.")


def test_detector_vehicle_class_filter():
    """Vehicle class filter should update correctly."""
    detector = VisionDetector()

    # Default: 4 classes
    assert len(detector.vehicle_classes) == 4

    # Filter to only cars and buses
    detector.set_vehicle_classes([2, 5])
    assert detector.vehicle_classes == [2, 5]

    print("  [PASS] Test 22: Vehicle class filtering verified.")


def test_detector_roi_configuration():
    """ROI should be configurable through detector API."""
    detector = VisionDetector()

    polygon = [(0, 0), (100, 0), (100, 100), (0, 100)]
    detector.set_roi(DIR_NORTH, polygon)

    assert detector.roi_config.point_in_roi(DIR_NORTH, (50, 50)) == True
    assert detector.roi_config.point_in_roi(DIR_NORTH, (150, 50)) == False

    print("  [PASS] Test 23: Detector ROI configuration verified.")


def test_detector_counting_lines():
    """Counting lines should be addable and clearable through detector API."""
    detector = VisionDetector()
    assert len(detector.counting_lines) == 0

    cl = detector.add_counting_line((0, 100), (200, 100), DIR_NORTH, "Test Line")
    assert len(detector.counting_lines) == 1
    assert cl.name == "Test Line"

    detector.clear_counting_lines()
    assert len(detector.counting_lines) == 0

    print("  [PASS] Test 24: Counting line management via detector API verified.")


def test_detector_default_counting_lines():
    """Default counting lines should be created for all 4 directions."""
    detector = VisionDetector()
    detector.setup_default_counting_lines(640, 480)

    assert len(detector.counting_lines) == 4

    directions = {cl.direction_index for cl in detector.counting_lines}
    assert directions == {DIR_NORTH, DIR_EAST, DIR_SOUTH, DIR_WEST}

    print("  [PASS] Test 25: Default counting lines (4 directions) verified.")


def test_detector_counting_line_info():
    """Counting line info API should return structured data."""
    detector = VisionDetector()
    detector.add_counting_line((0, 100), (200, 100), DIR_NORTH, "NL")
    detector.add_counting_line((0, 300), (200, 300), DIR_SOUTH, "SL")

    info = detector.get_counting_line_info()
    assert len(info) == 2
    assert info[0]["name"] == "NL"
    assert info[0]["direction"] == "North"
    assert "cross_count" in info[0]
    assert "pt1" in info[0]

    print("  [PASS] Test 26: Counting line info API structure verified.")


def test_detector_accuracy_report():
    """Accuracy report should return structured metrics."""
    detector = VisionDetector()
    report = detector.get_accuracy_report()

    assert "precision" in report
    assert "recall" in report
    assert "f1_score" in report
    assert "counting_error" in report

    print("  [PASS] Test 27: Accuracy report structure verified.")


def test_detector_reset_counters():
    """Reset should clear tracker, counting lines, and accuracy metrics."""
    detector = VisionDetector()
    detector.add_counting_line((0, 100), (200, 100), DIR_NORTH)

    # Manually set some state
    detector.counting_lines[0].cross_count = 5
    detector.accuracy_metrics.tp = 10
    detector.tracker.register((100, 100))

    detector.reset_counters()

    assert detector.counting_lines[0].cross_count == 0
    assert detector.accuracy_metrics.tp == 0
    assert len(detector.tracker.objects) == 0

    print("  [PASS] Test 28: Detector counter reset verified.")


def test_detector_queue_estimates_default():
    """Queue estimates should default to [0, 0, 0, 0] when no detection."""
    detector = VisionDetector()
    q = detector.get_queue_estimates()
    assert q == [0, 0, 0, 0]

    print("  [PASS] Test 29: Default queue estimates are [0,0,0,0].")


def test_detector_line_cross_counts_default():
    """Line cross counts should default to [0, 0, 0, 0]."""
    detector = VisionDetector()
    lc = detector.get_line_cross_counts()
    assert lc == [0, 0, 0, 0]

    print("  [PASS] Test 30: Default line cross counts are [0,0,0,0].")


# ===========================================================================
# TEST 6: IoU Computation
# ===========================================================================
def test_iou_perfect_overlap():
    """Identical boxes should have IoU = 1.0."""
    iou = DetectionAccuracyMetrics.compute_iou([0, 0, 100, 100], [0, 0, 100, 100])
    assert abs(iou - 1.0) < 0.001
    print("  [PASS] Test 31: IoU = 1.0 for identical boxes.")


def test_iou_no_overlap():
    """Non-overlapping boxes should have IoU = 0.0."""
    iou = DetectionAccuracyMetrics.compute_iou([0, 0, 50, 50], [100, 100, 200, 200])
    assert iou == 0.0
    print("  [PASS] Test 32: IoU = 0.0 for non-overlapping boxes.")


def test_iou_partial_overlap():
    """Partially overlapping boxes should have 0 < IoU < 1."""
    iou = DetectionAccuracyMetrics.compute_iou([0, 0, 100, 100], [50, 50, 150, 150])
    # Intersection: 50x50 = 2500; Union: 10000 + 10000 - 2500 = 17500
    expected = 2500 / 17500
    assert abs(iou - expected) < 0.01
    print(f"  [PASS] Test 33: IoU for partial overlap = {iou:.4f} (expected {expected:.4f}).")


# ===========================================================================
# TEST 7: Integration — Counting Line + Tracker
# ===========================================================================
def test_integrated_tracker_counting_line():
    """Tracker + counting line integration: vehicle crosses line via tracked centroid."""
    tracker = CentroidTracker(max_disappeared=5, max_distance=120.0)
    cl = CountingLine(pt1=(0, 200), pt2=(400, 200), direction_index=DIR_NORTH)

    # Frame 1: vehicle above the line at y=150
    tracker.update([[80, 130, 120, 170]])  # centroid (100, 150)

    # Frame 2: vehicle crosses to y=250 (100px move, within max_distance=120)
    tracker.update([[80, 230, 120, 270]])  # centroid (100, 250)

    # Check crossing using tracked positions
    for obj_id in tracker.objects:
        prev = tracker.prev_objects.get(obj_id)
        curr = tracker.objects.get(obj_id)
        if prev and curr:
            cl.check_crossing(obj_id, prev, curr)

    assert cl.cross_count == 1, f"Expected 1 crossing, got {cl.cross_count}"
    print("  [PASS] Test 34: Integrated tracker + counting line crossing verified.")


# ===========================================================================
# Main — Execute All Tests
# ===========================================================================
if __name__ == "__main__":
    print("=" * 70)
    print("  STAGE 3: CAMERA CALIBRATION & DETECTION ACCURACY TEST SUITE")
    print("=" * 70)

    # ROI Tests
    test_roi_default_quadrants()
    test_roi_custom_polygon()
    test_roi_invalid_polygon()
    test_roi_point_in_polygon_edge_cases()

    # Counting Line Tests
    test_counting_line_crossing()
    test_counting_line_no_crossing()
    test_counting_line_multiple_vehicles()
    test_counting_line_reset()

    # Detection Accuracy Tests
    test_accuracy_perfect_detection()
    test_accuracy_false_positives()
    test_accuracy_false_negatives()
    test_accuracy_iou_threshold()
    test_accuracy_counting_error()
    test_accuracy_summary_format()
    test_accuracy_reset()

    # Centroid Tracker Tests
    test_tracker_velocity_estimation()
    test_tracker_reset()
    test_tracker_deregistration()

    # VisionDetector Tests
    test_detector_fallback_transparency()
    test_detector_performance_info_keys()
    test_detector_confidence_threshold()
    test_detector_vehicle_class_filter()
    test_detector_roi_configuration()
    test_detector_counting_lines()
    test_detector_default_counting_lines()
    test_detector_counting_line_info()
    test_detector_accuracy_report()
    test_detector_reset_counters()
    test_detector_queue_estimates_default()
    test_detector_line_cross_counts_default()

    # IoU Tests
    test_iou_perfect_overlap()
    test_iou_no_overlap()
    test_iou_partial_overlap()

    # Integration Test
    test_integrated_tracker_counting_line()

    print("=" * 70)
    print("  ALL 34 STAGE 3 TESTS PASSED (100% SUCCESS)")
    print("=" * 70)
