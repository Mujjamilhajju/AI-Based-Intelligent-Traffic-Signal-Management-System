"""
vehicle_counter.py
------------------
Virtual Counting Line (Tripwire) & Directional Flow Manager.

Capabilities:
  1. Virtual Line Segment Geometry:
     - Configurable line segments (pt1 -> pt2) across individual lanes.
  2. Crossing Detection:
     - Detects when vehicle trajectory crosses from one side of the line to the other.
  3. De-Duplication Guard:
     - Each vehicle tracking ID is counted at most once per approach direction.
  4. Directional Registers:
     - Maintains independent counts for North, East, South, and West.
"""

DIR_NORTH = 0
DIR_EAST  = 1
DIR_SOUTH = 2
DIR_WEST  = 3
DIRECTION_NAMES = ["North", "East", "South", "West"]


class CountingLine:
    """Individual virtual counting line segment."""
    def __init__(self, pt1, pt2, direction_index, name=""):
        self.pt1 = (int(pt1[0]), int(pt1[1]))
        self.pt2 = (int(pt2[0]), int(pt2[1]))
        self.direction_index = direction_index
        self.direction_name = DIRECTION_NAMES[direction_index]
        self.name = name or f"{self.direction_name} Tripwire"

        self.counted_ids = set()
        self.crossing_count = 0

    def _cross_product(self, point):
        """Cross-product sign determines which side of the line point is on."""
        x1, y1 = self.pt1
        x2, y2 = self.pt2
        px, py = point
        return (x2 - x1) * (py - y1) - (y2 - y1) * (px - x1)

    def check_crossing(self, vehicle_id, prev_point, curr_point):
        """
        Returns True if vehicle trajectory crossed the line segment and was not previously counted.
        """
        if vehicle_id in self.counted_ids:
            return False
        if prev_point is None or curr_point is None:
            return False

        side_prev = self._cross_product(prev_point)
        side_curr = self._cross_product(curr_point)

        # Cross product sign changes when crossing opposite sides
        if side_prev * side_curr < 0:
            self.counted_ids.add(vehicle_id)
            self.crossing_count += 1
            return True
        return False

    def reset(self):
        self.counted_ids.clear()
        self.crossing_count = 0


class VehicleCounter:
    """
    Manages directional virtual counting lines and aggregates vehicle tallies.
    """
    def __init__(self, frame_width=640, frame_height=480):
        self.frame_width = frame_width
        self.frame_height = frame_height
        self.lines = {}  # {direction_index: CountingLine}
        self.reset_to_default(frame_width, frame_height)

    def reset_to_default(self, w=None, h=None):
        if w is not None:
            self.frame_width = w
        if h is not None:
            self.frame_height = h
        w, h = self.frame_width, self.frame_height

        # North line (horizontal across top approach)
        self.lines[DIR_NORTH] = CountingLine((int(w * 0.25), int(h * 0.35)), (int(w * 0.75), int(h * 0.35)), DIR_NORTH)
        # East line (vertical across right approach)
        self.lines[DIR_EAST]  = CountingLine((int(w * 0.65), int(h * 0.20)), (int(w * 0.65), int(h * 0.80)), DIR_EAST)
        # South line (horizontal across bottom approach)
        self.lines[DIR_SOUTH] = CountingLine((int(w * 0.25), int(h * 0.65)), (int(w * 0.75), int(h * 0.65)), DIR_SOUTH)
        # West line (vertical across left approach)
        self.lines[DIR_WEST]  = CountingLine((int(w * 0.35), int(h * 0.20)), (int(w * 0.35), int(h * 0.80)), DIR_WEST)

    def set_counting_line(self, direction, pt1, pt2, name=""):
        dir_idx = self._parse_dir(direction)
        self.lines[dir_idx] = CountingLine(pt1, pt2, dir_idx, name=name)

    def update_tracks(self, tracks):
        """
        Process current tracked vehicles against all counting lines.
        Args:
            tracks: dict of {track_id: TrackedVehicle} from VehicleTracker.
        Returns:
            list of newly registered crossing events: [(track_id, direction_name)]
        """
        new_crossings = []
        for tid, track in tracks.items():
            if track.prev_centroid is not None and track.centroid is not None:
                for d, line in self.lines.items():
                    if line.check_crossing(tid, track.prev_centroid, track.centroid):
                        track.counted_directions.add(line.direction_name)
                        new_crossings.append((tid, line.direction_name))
        return new_crossings

    def get_counts(self):
        """Return directional counts [North, East, South, West]."""
        return [self.lines[d].crossing_count for d in range(4)]

    def get_counts_dict(self):
        return {DIRECTION_NAMES[d]: self.lines[d].crossing_count for d in range(4)}

    def get_total_count(self):
        return sum(self.get_counts())

    def reset(self):
        for line in self.lines.values():
            line.reset()

    def draw_lines(self, frame):
        """Overlay virtual counting lines and live cross counts on frame."""
        import cv2
        if frame is None:
            return frame

        line_colors = {
            DIR_NORTH: (255, 200, 0),
            DIR_EAST:  (0, 0, 255),
            DIR_SOUTH: (0, 255, 0),
            DIR_WEST:  (0, 165, 255)
        }

        for d, line in self.lines.items():
            col = line_colors.get(d, (255, 255, 255))
            cv2.line(frame, line.pt1, line.pt2, col, 2)
            cv2.circle(frame, line.pt1, 4, col, -1)
            cv2.circle(frame, line.pt2, 4, col, -1)

            # Display crossing tally text
            mx = int((line.pt1[0] + line.pt2[0]) / 2.0)
            my = int((line.pt1[1] + line.pt2[1]) / 2.0)
            txt = f"{line.direction_name}: {line.crossing_count}"
            cv2.putText(frame, txt, (mx - 30, my - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)

        return frame

    @staticmethod
    def _parse_dir(direction):
        if isinstance(direction, str):
            mapping = {"north": 0, "east": 1, "south": 2, "west": 3}
            direction = mapping.get(direction.lower(), 0)
        return int(direction)
