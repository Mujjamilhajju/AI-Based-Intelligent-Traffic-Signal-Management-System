"""
vehicle_tracker.py
------------------
Multi-Object Vehicle Tracking & Trajectory Estimation Module.

Capabilities:
  1. Centroid Tracking with Euclidean Distance Gating:
     - Maintains persistent, unique tracking IDs across frames.
     - Associates detections to existing tracks using distance matrices.
  2. Velocity & Movement Direction Estimation:
     - Calculates instantaneous velocity vectors (dx, dy).
     - Estimates movement heading (North, East, South, West).
  3. Trajectory History:
     - Stores historical centroid coordinates for virtual line-crossing analysis.
  4. Deregistration & Occlusion Handling:
     - Allows temporary disappearance up to `max_disappeared` frames before pruning.
"""

import math
from collections import deque

class TrackedVehicle:
    """Internal state for a single tracked vehicle."""
    def __init__(self, track_id, initial_centroid, max_history=30):
        self.id = track_id
        self.centroid = initial_centroid
        self.prev_centroid = None
        self.disappeared_count = 0
        self.trajectory = deque([initial_centroid], maxlen=max_history)
        self.dx = 0.0
        self.dy = 0.0
        self.estimated_heading = "Stationary"
        self.counted_directions = set()  # Records counting lines already crossed

    def update_position(self, new_centroid):
        self.prev_centroid = self.centroid
        self.centroid = new_centroid
        self.trajectory.append(new_centroid)
        self.disappeared_count = 0

        # Calculate movement vector
        if self.prev_centroid is not None:
            self.dx = self.centroid[0] - self.prev_centroid[0]
            self.dy = self.centroid[1] - self.prev_centroid[1]
            self._estimate_heading()

    def _estimate_heading(self):
        mag = math.hypot(self.dx, self.dy)
        if mag < 1.5:
            self.estimated_heading = "Stationary"
            return

        if abs(self.dx) > abs(self.dy):
            self.estimated_heading = "Eastbound" if self.dx > 0 else "Westbound"
        else:
            self.estimated_heading = "Southbound" if self.dy > 0 else "Northbound"


class VehicleTracker:
    """
    Persistent vehicle tracker implementing nearest-neighbour centroid matching.
    """
    def __init__(self, max_disappeared=15, max_distance=60.0, max_history=30):
        self.next_id = 1
        self.tracks = {}  # {track_id: TrackedVehicle}
        self.max_disappeared = max_disappeared
        self.max_distance = max_distance
        self.max_history = max_history

    def update(self, detections):
        """
        Update tracking state with current frame's detections.
        Args:
            detections: list of DetectionResult objects or list of bounding boxes [x1, y1, x2, y2].
        Returns:
            dict of {track_id: TrackedVehicle}
        """
        # Extract centroids from detections
        input_centroids = []
        is_detection_objects = False

        if detections and hasattr(detections[0], 'cx'):
            is_detection_objects = True
            input_centroids = [(d.cx, d.cy) for d in detections]
        elif detections:
            for box in detections:
                cx = int((box[0] + box[2]) / 2.0)
                cy = int((box[1] + box[3]) / 2.0)
                input_centroids.append((cx, cy))

        # Handle empty detections frame
        if not input_centroids:
            for track_id in list(self.tracks.keys()):
                self.tracks[track_id].disappeared_count += 1
                if self.tracks[track_id].disappeared_count > self.max_disappeared:
                    self.deregister(track_id)
            return self.tracks

        # If no active tracks, register all inputs
        if not self.tracks:
            for i, c in enumerate(input_centroids):
                track = self.register(c)
                if is_detection_objects:
                    detections[i].tracking_id = track.id
            return self.tracks

        # Existing tracks and centroids
        track_ids = list(self.tracks.keys())
        track_centroids = [self.tracks[tid].centroid for tid in track_ids]

        # Greedy nearest-neighbour matching with distance threshold
        used_tracks = set()
        used_inputs = set()

        for r, t_cent in enumerate(track_centroids):
            best_dist = float('inf')
            best_col = -1
            for c_idx, inp_cent in enumerate(input_centroids):
                if c_idx in used_inputs:
                    continue
                dist = math.hypot(t_cent[0] - inp_cent[0], t_cent[1] - inp_cent[1])
                if dist < best_dist and dist <= self.max_distance:
                    best_dist = dist
                    best_col = c_idx

            if best_col != -1:
                tid = track_ids[r]
                self.tracks[tid].update_position(input_centroids[best_col])
                used_tracks.add(r)
                used_inputs.add(best_col)
                if is_detection_objects:
                    detections[best_col].tracking_id = tid

        # Handle tracks that disappeared in this frame
        for r, tid in enumerate(track_ids):
            if r not in used_tracks:
                self.tracks[tid].disappeared_count += 1
                if self.tracks[tid].disappeared_count > self.max_disappeared:
                    self.deregister(tid)

        # Register new detections as new tracks
        for c_idx in range(len(input_centroids)):
            if c_idx not in used_inputs:
                track = self.register(input_centroids[c_idx])
                if is_detection_objects:
                    detections[c_idx].tracking_id = track.id

        return self.tracks

    def register(self, centroid):
        track = TrackedVehicle(self.next_id, centroid, max_history=self.max_history)
        self.tracks[self.next_id] = track
        self.next_id += 1
        return track

    def deregister(self, track_id):
        if track_id in self.tracks:
            del self.tracks[track_id]

    def reset(self):
        self.tracks.clear()
        self.next_id = 1

    def get_track(self, track_id):
        return self.tracks.get(track_id)

    @property
    def active_track_count(self):
        return len(self.tracks)
