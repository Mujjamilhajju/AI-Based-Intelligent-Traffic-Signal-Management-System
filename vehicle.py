"""
vehicle.py
----------
Defines vehicle classes, classification (Car, Bus, Truck, Motorcycle, Emergency),
kinetics, queue spacing, stop lines, and visual styling.
"""

import pygame
import random
import time

# ── Vehicle Classification Constants ─────────────────────────────────────────
TYPE_CAR        = "Car"
TYPE_BUS        = "Bus"
TYPE_TRUCK      = "Truck"
TYPE_MOTORCYCLE = "Motorcycle"
TYPE_EMERGENCY  = "Emergency"

# Dimensions & attributes by vehicle type
VEHICLE_SPECS = {
    TYPE_CAR: {
        "width": 18,
        "length": 32,
        "speed": 2.6,
        "colors": [
            (59, 130, 246),   # Royal Blue
            (239, 68, 68),    # Crimson Red
            (248, 250, 252),  # Pearl White
            (148, 163, 184),  # Slate Silver
            (234, 179, 8),    # Amber
        ]
    },
    TYPE_BUS: {
        "width": 20,
        "length": 50,
        "speed": 2.1,
        "colors": [
            (234, 179, 8),    # Yellow School/Transit Bus
            (245, 158, 11),   # Golden Bus
        ]
    },
    TYPE_TRUCK: {
        "width": 21,
        "length": 46,
        "speed": 2.0,
        "colors": [
            (180, 83, 9),     # Cargo Brown
            (100, 116, 139),  # Heavy Slate
        ]
    },
    TYPE_MOTORCYCLE: {
        "width": 10,
        "length": 22,
        "speed": 3.2,
        "colors": [
            (168, 85, 247),   # Purple
            (14, 165, 233),   # Cyan
            (239, 68, 68),    # Red
        ]
    },
    TYPE_EMERGENCY: {
        "width": 20,
        "length": 38,
        "speed": 4.2,
        "colors": [
            (255, 255, 255),  # Pure White Ambulance
        ]
    }
}

SPAWN_MARGIN = 70


class Vehicle:
    """
    Simulated vehicle entity with collision avoidance and queue physics.
    """
    _id_counter = 0

    def __init__(self, direction, vtype=TYPE_CAR, cx=450, cy=350, stop_dist=95, lane_offset=18, win_w=900, win_h=700):
        Vehicle._id_counter += 1
        self.id = Vehicle._id_counter
        self.direction = direction  # 0=North, 1=East, 2=South, 3=West
        self.vtype = vtype
        self.spec = VEHICLE_SPECS[vtype]
        self.width = self.spec["width"]
        self.length = self.spec["length"]
        self.speed = self.spec["speed"]
        self.color = random.choice(self.spec["colors"])

        self.waiting = False
        self.passed = False
        self.done = False
        self.wait_time = 0.0

        # Geometry references
        self.cx = cx
        self.cy = cy
        self.stop_dist = stop_dist
        self.lane_offset = lane_offset
        self.win_w = win_w
        self.win_h = win_h

        # In standard right-hand driving rules:
        # North incoming (heading down): x = cx + lane_offset (right lane of vertical road)
        # East incoming (heading left): y = cy - lane_offset (top lane of horizontal road)
        # South incoming (heading up): x = cx - lane_offset (left lane of vertical road)
        # West incoming (heading right): y = cy + lane_offset (bottom lane of horizontal road)

        if direction == 0:  # North -> heading Down
            self.x = cx + lane_offset
            self.y = -SPAWN_MARGIN
            self.stop_pos = cy - stop_dist
        elif direction == 1:  # East -> heading Left
            self.x = win_w + SPAWN_MARGIN
            self.y = cy - lane_offset
            self.stop_pos = cx + stop_dist
        elif direction == 2:  # South -> heading Up
            self.x = cx - lane_offset
            self.y = win_h + SPAWN_MARGIN
            self.stop_pos = cy + stop_dist
        else:  # West -> heading Right
            self.x = -SPAWN_MARGIN
            self.y = cy + lane_offset
            self.stop_pos = cx - stop_dist

    @property
    def is_emergency(self):
        return self.vtype == TYPE_EMERGENCY

    def update(self, signal_is_green, lead_vehicle=None, dt=1.0/60.0, speed_multiplier=1.0):
        if self.done:
            return

        effective_speed = self.speed * speed_multiplier
        step = effective_speed

        # Compatibility: if an integer position was passed instead of lead_vehicle
        pos = 0
        if isinstance(lead_vehicle, (int, float)):
            pos = int(lead_vehicle)
            lead_vehicle = None

        # Safe bumper-to-bumper following distance
        if lead_vehicle is not None:
            min_headway = (self.length / 2.0) + (lead_vehicle.length / 2.0) + 12.0
        else:
            min_headway = (self.length + 12.0) * pos

        # -------------------------------------------------------------
        # Direction 0: North -> moving down (+y)
        # -------------------------------------------------------------
        if self.direction == 0:
            if not self.passed:
                target = self.stop_pos if not signal_is_green else 999999.0
                if lead_vehicle is not None:
                    target = min(target, lead_vehicle.y - min_headway)
                elif pos > 0 and not signal_is_green:
                    target = self.stop_pos - min_headway

                if self.y + step >= target:
                    self.y = target
                    self.waiting = True
                    self.wait_time += dt
                else:
                    self.waiting = False
                    self.y += step

                if signal_is_green and self.y > self.stop_pos:
                    self.passed = True
                    self.waiting = False
            else:
                self.waiting = False
                self.y += step
                if self.y > self.win_h + SPAWN_MARGIN:
                    self.done = True

        # -------------------------------------------------------------
        # Direction 1: East -> moving left (-x)
        # -------------------------------------------------------------
        elif self.direction == 1:
            if not self.passed:
                target = self.stop_pos if not signal_is_green else -999999.0
                if lead_vehicle is not None:
                    target = max(target, lead_vehicle.x + min_headway)
                elif pos > 0 and not signal_is_green:
                    target = self.stop_pos + min_headway

                if self.x - step <= target:
                    self.x = target
                    self.waiting = True
                    self.wait_time += dt
                else:
                    self.waiting = False
                    self.x -= step

                if signal_is_green and self.x < self.stop_pos:
                    self.passed = True
                    self.waiting = False
            else:
                self.waiting = False
                self.x -= step
                if self.x < -SPAWN_MARGIN:
                    self.done = True

        # -------------------------------------------------------------
        # Direction 2: South -> moving up (-y)
        # -------------------------------------------------------------
        elif self.direction == 2:
            if not self.passed:
                target = self.stop_pos if not signal_is_green else -999999.0
                if lead_vehicle is not None:
                    target = max(target, lead_vehicle.y + min_headway)
                elif pos > 0 and not signal_is_green:
                    target = self.stop_pos + min_headway

                if self.y - step <= target:
                    self.y = target
                    self.waiting = True
                    self.wait_time += dt
                else:
                    self.waiting = False
                    self.y -= step

                if signal_is_green and self.y < self.stop_pos:
                    self.passed = True
                    self.waiting = False
            else:
                self.waiting = False
                self.y -= step
                if self.y < -SPAWN_MARGIN:
                    self.done = True

        # -------------------------------------------------------------
        # Direction 3: West -> moving right (+x)
        # -------------------------------------------------------------
        else:
            if not self.passed:
                target = self.stop_pos if not signal_is_green else 999999.0
                if lead_vehicle is not None:
                    target = min(target, lead_vehicle.x - min_headway)
                elif pos > 0 and not signal_is_green:
                    target = self.stop_pos - min_headway

                if self.x + step >= target:
                    self.x = target
                    self.waiting = True
                    self.wait_time += dt
                else:
                    self.waiting = False
                    self.x += step

                if signal_is_green and self.x > self.stop_pos:
                    self.passed = True
                    self.waiting = False
            else:
                self.waiting = False
                self.x += step
                if self.x > self.win_w + SPAWN_MARGIN:
                    self.done = True

    def draw(self, surface):
        if self.done:
            return

        if self.direction in (0, 2):
            bw, bh = self.width, self.length
        else:
            bw, bh = self.length, self.width

        rect = pygame.Rect(int(self.x - bw / 2), int(self.y - bh / 2), bw, bh)

        # Vehicle Body Shadow
        shadow_rect = rect.move(2, 2)
        pygame.draw.rect(surface, (15, 23, 42, 100), shadow_rect, border_radius=4)

        # Main Chassis
        pygame.draw.rect(surface, self.color, rect, border_radius=4)
        pygame.draw.rect(surface, (20, 20, 20), rect, 1, border_radius=4)

        # Windshields & Roof styling
        glass_col = (186, 230, 253)

        if self.vtype == TYPE_EMERGENCY:
            # Flashing dual-color strobe beacon
            flash = int(time.time() * 10) % 2
            col1 = (239, 68, 68) if flash == 0 else (59, 130, 246)
            col2 = (59, 130, 246) if flash == 0 else (239, 68, 68)

            pygame.draw.circle(surface, col1, (int(self.x - 4), int(self.y)), 3)
            pygame.draw.circle(surface, col2, (int(self.x + 4), int(self.y)), 3)

            # Red Cross on roof
            pygame.draw.line(surface, (220, 38, 38), (self.x - 5, self.y), (self.x + 5, self.y), 2)
            pygame.draw.line(surface, (220, 38, 38), (self.x, self.y - 5), (self.x, self.y + 5), 2)
            return

        if self.vtype == TYPE_MOTORCYCLE:
            # Handlebars + Helmet
            pygame.draw.circle(surface, (241, 245, 249), (int(self.x), int(self.y)), 3)
            return

        if self.vtype == TYPE_BUS:
            # Bus windows along side
            if self.direction in (0, 2):
                pygame.draw.rect(surface, glass_col, (rect.x + 2, rect.y + 4, bw - 4, 6), border_radius=2)
                pygame.draw.rect(surface, glass_col, (rect.x + 2, rect.bottom - 10, bw - 4, 6), border_radius=2)
            else:
                pygame.draw.rect(surface, glass_col, (rect.x + 4, rect.y + 2, 6, bh - 4), border_radius=2)
                pygame.draw.rect(surface, glass_col, (rect.right - 10, rect.y + 2, 6, bh - 4), border_radius=2)
            return

        if self.vtype == TYPE_TRUCK:
            # Cab + Cargo separator
            if self.direction == 0:
                pygame.draw.rect(surface, glass_col, (rect.x + 2, rect.bottom - 10, bw - 4, 6), border_radius=1)
                pygame.draw.line(surface, (50, 50, 50), (rect.x, rect.y + 14), (rect.right, rect.y + 14), 2)
            elif self.direction == 2:
                pygame.draw.rect(surface, glass_col, (rect.x + 2, rect.top + 4, bw - 4, 6), border_radius=1)
                pygame.draw.line(surface, (50, 50, 50), (rect.x, rect.bottom - 14), (rect.right, rect.bottom - 14), 2)
            elif self.direction == 1:
                pygame.draw.rect(surface, glass_col, (rect.x + 4, rect.y + 2, 6, bh - 4), border_radius=1)
                pygame.draw.line(surface, (50, 50, 50), (rect.right - 14, rect.y), (rect.right - 14, rect.bottom), 2)
            else:
                pygame.draw.rect(surface, glass_col, (rect.right - 10, rect.y + 2, 6, bh - 4), border_radius=1)
                pygame.draw.line(surface, (50, 50, 50), (rect.x + 14, rect.y), (rect.x + 14, rect.bottom), 2)
            return

        # Regular passenger car windshields
        if self.direction == 0:  # moving down
            pygame.draw.rect(surface, glass_col, (rect.x + 3, rect.bottom - 9, bw - 6, 6), border_radius=2)
            pygame.draw.rect(surface, (100, 116, 139), (rect.x + 3, rect.top + 4, bw - 6, 4), border_radius=1)
        elif self.direction == 2:  # moving up
            pygame.draw.rect(surface, glass_col, (rect.x + 3, rect.top + 3, bw - 6, 6), border_radius=2)
            pygame.draw.rect(surface, (100, 116, 139), (rect.x + 3, rect.bottom - 8, bw - 6, 4), border_radius=1)
        elif self.direction == 1:  # moving left
            pygame.draw.rect(surface, glass_col, (rect.x + 3, rect.y + 3, 6, bh - 6), border_radius=2)
            pygame.draw.rect(surface, (100, 116, 139), (rect.right - 8, rect.y + 3, 4, bh - 6), border_radius=1)
        else:  # moving right
            pygame.draw.rect(surface, glass_col, (rect.right - 9, rect.y + 3, 6, bh - 6), border_radius=2)
            pygame.draw.rect(surface, (100, 116, 139), (rect.x + 4, rect.y + 3, 4, bh - 6), border_radius=1)
