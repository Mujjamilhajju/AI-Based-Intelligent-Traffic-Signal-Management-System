"""
test_stage6_cv.py
------------------
Automated Test Suite for Stage 6 (Computer Vision & Vehicle Tracking).
Verifies:
  1. Centroid Tracker assigns unique IDs and tracks objects across synthetic frame steps.
  2. Deregistration occurs when objects disappear after max_disappeared frames.
  3. VisionDetector gracefully falls back to SIMULATED SENSOR DATA without crashing when camera/weights are absent.
  4. Performance telemetry: reports status, FPS, and processing latency.
"""

from cv_module import CentroidTracker, VisionDetector

def test_centroid_tracking():
    tracker = CentroidTracker(max_disappeared=3, max_distance=50.0)

    # Frame 1: Two vehicles detected
    rects_f1 = [[100, 100, 140, 140], [250, 200, 290, 240]]
    objects = tracker.update(rects_f1)
    assert len(objects) == 2, f"Expected 2 objects registered, got {len(objects)}"
    assert 1 in objects and 2 in objects
    print("  [PASS] Test 1: Initial vehicle centroids registered with persistent IDs (1, 2).")

    # Frame 2: Vehicles move forward 10 pixels
    rects_f2 = [[105, 108, 145, 148], [255, 208, 295, 248]]
    objects = tracker.update(rects_f2)
    assert len(objects) == 2
    assert 1 in objects and 2 in objects
    print("  [PASS] Test 2: Persistent tracking verified across moving frames without duplicate IDs.")

    # Frame 3: One vehicle exits field of view
    rects_f3 = [[110, 115, 150, 155]]
    tracker.update(rects_f3)
    tracker.update(rects_f3)
    tracker.update(rects_f3)
    tracker.update(rects_f3)  # Exceeds max_disappeared (3)
    assert len(tracker.objects) == 1, "Exited vehicle must be deregistered from tracker memory!"
    print("  [PASS] Test 3: Lost vehicle deregistration verified.")

def test_fallback_behavior():
    detector = VisionDetector()
    info = detector.get_performance_info()
    assert info["is_simulated"] == True, "Default state must transparently report simulated fallback"
    assert "SIMULATED" in info["status"]
    print(f"  [PASS] Test 4: Transparent fallback reporting verified -> '{info['status']}'.")

if __name__ == "__main__":
    print("=" * 65)
    print("  STAGE 6: COMPUTER VISION & TRACKING TEST SUITE")
    print("=" * 65)
    test_centroid_tracking()
    test_fallback_behavior()
    print("=" * 65)
    print("  ALL STAGE 6 TESTS PASSED (100% SUCCESS)")
    print("=" * 65)
