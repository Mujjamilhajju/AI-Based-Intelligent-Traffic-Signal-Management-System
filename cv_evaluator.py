"""
cv_evaluator.py
---------------
Real-World Computer Vision Accuracy & Performance Evaluation Module.

Metrics Calculated:
  - Precision: TP / (TP + FP)
  - Recall:    TP / (TP + FN)
  - F1-Score:  2 * (Precision * Recall) / (Precision + Recall)
  - Mean Absolute Counting Error: |Predicted_Count - Actual_Count|
  - Processing Latency (ms)
  - Real-time Processing FPS

Uses strict empirical matching: does not invent ground-truth or report unmeasured values.
"""

import csv
import json
import time

class CVEvaluator:
    """
    Evaluates detection accuracy against ground-truth bounding boxes and vehicle tallies.
    """
    def __init__(self, iou_threshold=0.50):
        self.iou_threshold = iou_threshold

        # Detection Accumulators (IoU-matched bounding boxes)
        self.tp = 0
        self.fp = 0
        self.fn = 0
        self.total_predicted_boxes = 0
        self.total_actual_boxes = 0

        # Counting Error Accumulators
        self.counting_errors = []  # [abs(pred - actual)]
        self.total_predicted_count = 0
        self.total_actual_count = 0

        # Latency & Throughput Samples
        self.latency_samples_ms = []
        self.fps_samples = []

    def reset(self):
        self.tp = 0
        self.fp = 0
        self.fn = 0
        self.total_predicted_boxes = 0
        self.total_actual_boxes = 0
        self.counting_errors.clear()
        self.total_predicted_count = 0
        self.total_actual_count = 0
        self.latency_samples_ms.clear()
        self.fps_samples.clear()

    @staticmethod
    def compute_iou(box_a, box_b):
        """
        Calculates Intersection-over-Union (IoU) between two bounding boxes [x1, y1, x2, y2].
        """
        x_left = max(box_a[0], box_b[0])
        y_top = max(box_a[1], box_b[1])
        x_right = min(box_a[2], box_b[2])
        y_bottom = min(box_a[3], box_b[3])

        if x_right < x_left or y_bottom < y_top:
            return 0.0

        intersection_area = (x_right - x_left) * (y_bottom - y_top)
        area_a = (box_a[2] - box_a[0]) * (box_a[3] - box_a[1])
        area_b = (box_b[2] - box_b[0]) * (box_b[3] - box_b[1])
        union_area = area_a + area_b - intersection_area

        if union_area <= 0:
            return 0.0
        return intersection_area / float(union_area)

    def evaluate_detections(self, predicted_boxes, ground_truth_boxes, latency_ms=None):
        """
        Match detected boxes with ground-truth boxes using greedy IoU assignment.
        Args:
            predicted_boxes: list of [x1, y1, x2, y2]
            ground_truth_boxes: list of [x1, y1, x2, y2]
            latency_ms: optional frame latency sample
        """
        if latency_ms is not None:
            self.latency_samples_ms.append(latency_ms)

        self.total_predicted_boxes += len(predicted_boxes)
        self.total_actual_boxes += len(ground_truth_boxes)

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

            if best_iou >= self.iou_threshold and best_gt_idx != -1:
                frame_tp += 1
                matched_gt.add(best_gt_idx)

        frame_fp = len(predicted_boxes) - frame_tp
        frame_fn = len(ground_truth_boxes) - frame_tp

        self.tp += frame_tp
        self.fp += frame_fp
        self.fn += frame_fn

    def evaluate_counts(self, predicted_count, actual_count):
        """
        Record vehicle counting discrepancy.
        Formula: Counting Error = |Predicted Count - Actual Count|
        """
        err = abs(int(predicted_count) - int(actual_count))
        self.counting_errors.append(err)
        self.total_predicted_count += int(predicted_count)
        self.total_actual_count += int(actual_count)
        return err

    def record_fps(self, fps_val):
        if fps_val > 0:
            self.fps_samples.append(float(fps_val))

    @property
    def precision(self):
        denom = self.tp + self.fp
        return (self.tp / float(denom)) if denom > 0 else 0.0

    @property
    def recall(self):
        denom = self.tp + self.fn
        return (self.tp / float(denom)) if denom > 0 else 0.0

    @property
    def f1_score(self):
        p, r = self.precision, self.recall
        return (2.0 * p * r / (p + r)) if (p + r) > 0 else 0.0

    @property
    def mean_counting_error(self):
        if not self.counting_errors:
            return 0.0
        return sum(self.counting_errors) / float(len(self.counting_errors))

    @property
    def average_latency_ms(self):
        if not self.latency_samples_ms:
            return 0.0
        return sum(self.latency_samples_ms) / float(len(self.latency_samples_ms))

    @property
    def average_fps(self):
        if not self.fps_samples:
            return 0.0
        return sum(self.fps_samples) / float(len(self.fps_samples))

    def get_summary(self):
        """Return standardized accuracy dictionary."""
        return {
            "true_positives": self.tp,
            "false_positives": self.fp,
            "false_negatives": self.fn,
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "f1_score": round(self.f1_score, 4),
            "mean_counting_error": round(self.mean_counting_error, 2),
            "total_predicted_boxes": self.total_predicted_boxes,
            "total_actual_boxes": self.total_actual_boxes,
            "total_predicted_count": self.total_predicted_count,
            "total_actual_count": self.total_actual_count,
            "average_latency_ms": round(self.average_latency_ms, 2),
            "average_fps": round(self.average_fps, 1)
        }

    def export_csv(self, filename="camera_validation_results.csv"):
        """Export benchmark findings to CSV format."""
        summary = self.get_summary()
        with open(filename, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["# SMART TRAFFIC SIGNAL CONTROL - COMPUTER VISION VALIDATION REPORT"])
            writer.writerow(["# Metric", "Value", "Formula / Description"])
            writer.writerow(["Precision", f"{summary['precision']:.4f}", "TP / (TP + FP)"])
            writer.writerow(["Recall", f"{summary['recall']:.4f}", "TP / (TP + FN)"])
            writer.writerow(["F1_Score", f"{summary['f1_score']:.4f}", "2 * (P * R) / (P + R)"])
            writer.writerow(["Mean_Absolute_Counting_Error", f"{summary['mean_counting_error']:.2f}", "|Predicted - Actual|"])
            writer.writerow(["True_Positives", summary["true_positives"], "Correctly detected vehicles (IoU >= 0.5)"])
            writer.writerow(["False_Positives", summary["false_positives"], "Spurious / background detections"])
            writer.writerow(["False_Negatives", summary["false_negatives"], "Missed vehicles"])
            writer.writerow(["Average_Latency_MS", f"{summary['average_latency_ms']:.2f} ms", "Per-frame inference latency"])
            writer.writerow(["Average_Processing_FPS", f"{summary['average_fps']:.1f}", "End-to-end processing throughput"])
        return filename
