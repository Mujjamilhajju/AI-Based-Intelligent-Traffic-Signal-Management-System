"""
roi_manager.py
--------------
Polygonal Region of Interest (ROI) Configuration & Spatial Filtering Module.

Defines directional detection zones for:
  - North Approach
  - East Approach
  - South Approach
  - West Approach

Features:
  1. Configurable Polygonal Vertices:
     - Adapts to different camera perspectives, mounting angles, and lane layouts.
  2. Spatial Inclusion Testing:
     - Robust Ray-Casting algorithm for convex and concave polygons.
  3. Visual Annotation:
     - Overlays colored ROI boundaries and labels directly onto video frames.
"""

DIR_NORTH = 0
DIR_EAST  = 1
DIR_SOUTH = 2
DIR_WEST  = 3
DIRECTION_NAMES = ["North", "East", "South", "West"]

# Visual color mapping (BGR for OpenCV)
ROI_COLORS = {
    DIR_NORTH: (246, 130, 59),   # Blue
    DIR_EAST:  (68, 68, 239),    # Red
    DIR_SOUTH: (129, 185, 16),   # Emerald Green
    DIR_WEST:  (22, 115, 249)    # Orange
}


class ROIManager:
    """
    Manages directional approach zones and tests point inclusion.
    """
    def __init__(self, frame_width=640, frame_height=480):
        self.frame_width = frame_width
        self.frame_height = frame_height
        self._rois = {}
        self.reset_to_default(frame_width, frame_height)

    def reset_to_default(self, w=None, h=None):
        """Generate balanced quadrant polygons matching typical 4-way intersection views."""
        if w is not None:
            self.frame_width = w
        if h is not None:
            self.frame_height = h
        w, h = self.frame_width, self.frame_height

        # North Approach: Top central quadrant
        self._rois[DIR_NORTH] = [
            (int(w * 0.25), 0),
            (int(w * 0.75), 0),
            (int(w * 0.70), int(h * 0.40)),
            (int(w * 0.30), int(h * 0.40))
        ]
        # East Approach: Right quadrant
        self._rois[DIR_EAST] = [
            (int(w * 0.60), int(h * 0.25)),
            (w, int(h * 0.20)),
            (w, int(h * 0.80)),
            (int(w * 0.60), int(h * 0.75))
        ]
        # South Approach: Bottom central quadrant
        self._rois[DIR_SOUTH] = [
            (int(w * 0.30), int(h * 0.60)),
            (int(w * 0.70), int(h * 0.60)),
            (int(w * 0.75), h),
            (int(w * 0.25), h)
        ]
        # West Approach: Left quadrant
        self._rois[DIR_WEST] = [
            (0, int(h * 0.20)),
            (int(w * 0.40), int(h * 0.25)),
            (int(w * 0.40), int(h * 0.75)),
            (0, int(h * 0.80))
        ]

    def set_roi(self, direction, polygon):
        """
        Configure a custom polygonal ROI for a direction.
        Args:
            direction: 0 (North), 1 (East), 2 (South), 3 (West) or string.
            polygon: list of (x, y) tuples (minimum 3 vertices).
        """
        dir_idx = self._parse_direction(direction)
        if len(polygon) < 3:
            raise ValueError(f"Polygonal ROI must contain at least 3 vertices, got {len(polygon)}")
        self._rois[dir_idx] = [(int(pt[0]), int(pt[1])) for pt in polygon]

    def get_roi(self, direction):
        dir_idx = self._parse_direction(direction)
        return list(self._rois.get(dir_idx, []))

    def get_all_rois(self):
        return {DIRECTION_NAMES[d]: list(pts) for d, pts in self._rois.items()}

    def point_in_roi(self, direction, point):
        """
        Test if point (x, y) lies inside the configured ROI polygon using Ray-Casting.
        """
        dir_idx = self._parse_direction(direction)
        poly = self._rois.get(dir_idx, [])
        if len(poly) < 3:
            return False

        x, y = point
        inside = False
        n = len(poly)
        j = n - 1
        for i in range(n):
            xi, yi = poly[i]
            xj, yj = poly[j]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
                inside = not inside
            j = i
        return inside

    def classify_point(self, x, y):
        """
        Returns direction name ("North", "East", "South", "West") or None if outside all ROIs.
        """
        for d in range(4):
            if self.point_in_roi(d, (x, y)):
                return DIRECTION_NAMES[d]
        return None

    def draw_rois(self, frame, alpha=0.25):
        """Draw transparent shaded polygons and labeled outlines on frame."""
        import cv2
        import numpy as np
        if frame is None:
            return frame

        overlay = frame.copy()
        for d in range(4):
            pts = np.array(self._rois[d], np.int32)
            pts = pts.reshape((-1, 1, 2))
            col = ROI_COLORS[d]
            cv2.fillPoly(overlay, [pts], col)
            cv2.polylines(frame, [pts], isClosed=True, color=col, thickness=2)

            # Draw zone label
            if len(self._rois[d]) > 0:
                lx, ly = self._rois[d][0]
                label = f"{DIRECTION_NAMES[d]} Approach"
                cv2.putText(frame, label, (lx + 5, ly + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, col, 2)

        cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
        return frame

    @staticmethod
    def _parse_direction(direction):
        if isinstance(direction, str):
            mapping = {"north": 0, "east": 1, "south": 2, "west": 3}
            direction = mapping.get(direction.lower(), 0)
        return int(direction)
