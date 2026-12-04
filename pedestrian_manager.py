"""
pedestrian_manager.py
---------------------
Pedestrian Crossing Management System for Cyber-Physical Traffic Intersection.
Features:
  - Push-button pedestrian crossing requests for each crosswalk (North, East, South, West).
  - Pedestrian signal state machine: DON'T WALK (Solid Red) -> WALK (Green) -> FLASHING DON'T WALK (Amber countdown).
  - Configurable crossing time for accessibility testing.
  - Safe clearance intervals preventing conflicting vehicular green phases.
  - Tracking of pedestrian waiting time and request queues.
"""

# Pedestrian Signal States
PED_DONT_WALK = "DONT_WALK"
PED_WALK      = "WALK"
PED_CLEARANCE = "CLEARANCE"

DEFAULT_WALK_TIME = 7.0       # Green Walk sign duration (seconds)
DEFAULT_CLEARANCE_TIME = 5.0  # Flashing Don't Walk countdown clearance (seconds)


class PedestrianCrossing:
    """Represents a single pedestrian crosswalk approach."""
    def __init__(self, crosswalk_id, name, walk_time=DEFAULT_WALK_TIME, clearance_time=DEFAULT_CLEARANCE_TIME):
        self.id = crosswalk_id  # 0=North Crosswalk, 1=East, 2=South, 3=West
        self.name = name
        self.walk_time = walk_time
        self.clearance_time = clearance_time
        
        self.has_request = False
        self.waiting_pedestrians = 0
        self.request_time = 0.0
        self.accumulated_wait = 0.0
        
        self.state = PED_DONT_WALK
        self.countdown = 0.0
        self.active_crossers = 0

    def push_button(self, num_people=1, current_sim_time=0.0):
        """Pedestrian presses crossing button."""
        self.has_request = True
        self.waiting_pedestrians += num_people
        if self.waiting_pedestrians == num_people:
            self.request_time = current_sim_time

    def start_walk(self):
        """Grant walk phase."""
        self.state = PED_WALK
        self.countdown = self.walk_time
        self.active_crossers = max(1, self.waiting_pedestrians)
        self.waiting_pedestrians = 0
        self.has_request = False

    def update(self, dt, current_sim_time=0.0):
        """Tick pedestrian timers."""
        if self.has_request:
            self.accumulated_wait += dt

        if self.state == PED_WALK:
            self.countdown -= dt
            if self.countdown <= 0:
                self.state = PED_CLEARANCE
                self.countdown = self.clearance_time
        elif self.state == PED_CLEARANCE:
            self.countdown -= dt
            if self.countdown <= 0:
                self.state = PED_DONT_WALK
                self.countdown = 0.0
                self.active_crossers = 0


class PedestrianManager:
    """Manages all 4 crosswalks around the intersection."""
    def __init__(self):
        self.crossings = [
            PedestrianCrossing(0, "North Crosswalk"),
            PedestrianCrossing(1, "East Crosswalk"),
            PedestrianCrossing(2, "South Crosswalk"),
            PedestrianCrossing(3, "West Crosswalk"),
        ]
        self.total_pedestrians_served = 0
        self.total_pedestrian_wait_time = 0.0
        self.pedestrian_preemption_active = False
        self.active_crossing_id = None

    def request_crossing(self, crosswalk_id, count=1, sim_time=0.0):
        if 0 <= crosswalk_id < 4:
            self.crossings[crosswalk_id].push_button(count, sim_time)

    def has_any_request(self):
        return any(c.has_request for c in self.crossings)

    def get_longest_waiting_crossing(self):
        reqs = [c for c in self.crossings if c.has_request]
        if not reqs:
            return None
        return max(reqs, key=lambda c: c.accumulated_wait)

    def is_pedestrian_phase_active(self):
        return any(c.state in (PED_WALK, PED_CLEARANCE) for c in self.crossings)

    def update(self, dt, current_sim_time=0.0):
        for c in self.crossings:
            prev_state = c.state
            c.update(dt, current_sim_time)
            if prev_state in (PED_WALK, PED_CLEARANCE) and c.state == PED_DONT_WALK:
                self.total_pedestrians_served += c.active_crossers
                self.total_pedestrian_wait_time += c.accumulated_wait
                c.accumulated_wait = 0.0
                self.pedestrian_preemption_active = False
                self.active_crossing_id = None
