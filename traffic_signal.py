"""
traffic_signal.py
-----------------
Manages the state machine for a single traffic signal head
(RED → GREEN → YELLOW → RED …) and tracks elapsed / remaining time.
"""

import time

# ── Signal state constants ────────────────────────────────────────────────────
RED    = "RED"
YELLOW = "YELLOW"
GREEN  = "GREEN"

# ── Default durations (seconds) ───────────────────────────────────────────────
DEFAULT_GREEN_MIN  = 5
DEFAULT_GREEN_MAX  = 30
DEFAULT_YELLOW_DUR = 3
DEFAULT_RED_DUR    = 2   # brief "all-red" clearance between phases


class TrafficSignal:
    """
    Represents the signal head for one road approach.

    Attributes:
        direction (int): 0 = North, 1 = East, 2 = South, 3 = West.
        state (str): Current signal colour (RED / YELLOW / GREEN).
        green_duration (float): Allocated green time in seconds.
        yellow_duration (float): Fixed yellow-transition time.
        time_remaining (float): Seconds left in the current phase.
    """

    DIRECTION_NAMES = {0: "North", 1: "East", 2: "South", 3: "West"}

    def __init__(self, direction,
                 green_duration=DEFAULT_GREEN_MIN,
                 yellow_duration=DEFAULT_YELLOW_DUR):
        self.direction       = direction
        self.name            = self.DIRECTION_NAMES[direction]
        self.state           = RED
        self.green_duration  = green_duration
        self.yellow_duration = yellow_duration
        self.time_remaining  = 0.0
        self._last_tick      = time.time()

    # ── Phase setters ─────────────────────────────────────────────────────────

    def set_green(self, duration=None):
        """Switch this signal to GREEN for *duration* seconds."""
        if duration is not None:
            self.green_duration = duration
        self.state          = GREEN
        self.time_remaining = self.green_duration
        self._last_tick     = time.time()

    def set_yellow(self):
        """Switch this signal to YELLOW."""
        self.state          = YELLOW
        self.time_remaining = self.yellow_duration
        self._last_tick     = time.time()

    def set_red(self):
        """Switch this signal to RED."""
        self.state          = RED
        self.time_remaining = 0.0
        self._last_tick     = time.time()

    # ── Per-frame update ──────────────────────────────────────────────────────

    def update(self, dt):
        """
        Decrement time_remaining by *dt* seconds.

        Returns:
            bool: True when the current phase has expired.
        """
        if self.state in (GREEN, YELLOW):
            self.time_remaining = max(0.0, self.time_remaining - dt)
            return self.time_remaining == 0.0
        return False

    # ── Convenience queries ───────────────────────────────────────────────────

    @property
    def is_green(self):
        return self.state == GREEN

    @property
    def is_yellow(self):
        return self.state == YELLOW

    @property
    def is_red(self):
        return self.state == RED

    def pygame_color(self):
        """Return an (R, G, B) tuple matching the current state."""
        return {
            RED:    (220, 50,  50),
            YELLOW: (240, 200, 50),
            GREEN:  (50,  200, 80),
        }[self.state]

    def __repr__(self):
        return (f"<Signal {self.name} | {self.state} | "
                f"{self.time_remaining:.1f}s remaining>")
