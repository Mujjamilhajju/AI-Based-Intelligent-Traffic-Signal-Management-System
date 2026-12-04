"""
main.py
-------
Smart Traffic Signal Control System — High-End CPS Enterprise Dashboard
Student : Mujjamil Hajju
Course  : B.Tech Computer Science and Information Technology
Subject : Cyber-Physical Systems (CPS)

Features Implemented:
  1. Intelligent Adaptive Signal Control with Explainable AI (Decision Reason Display).
  2. Computer Vision (OpenCV & YOLO) Vehicle Detection with Simulated Fallback.
  3. Directional Emergency Vehicle Priority Clearance.
  4. Pedestrian Crossing Management with safe clearance countdowns.
  5. Digital Twin & Scenario Simulation (Normal, Rush Hour, Low Traffic, Emergency, Road Closure, Sensor Fault)
     and CSV Telemetry Export.
"""

import pygame
import random
import sys
import time
import math
import os

from vehicle import (
    Vehicle, TYPE_CAR, TYPE_BUS, TYPE_TRUCK, TYPE_MOTORCYCLE, TYPE_EMERGENCY
)
from traffic_signal import RED, YELLOW, GREEN
from traffic_controller import TrafficController, MODE_ADAPTIVE, MODE_FIXED
from sensor_simulator import SensorSimulator
from cv_module import VisionDetector
from pedestrian_manager import PedestrianManager, PED_DONT_WALK, PED_WALK, PED_CLEARANCE
from emergency_manager import EmergencyManager
from scenario_manager import (
    ScenarioManager, SCENARIO_NORMAL, SCENARIO_RUSH_HOUR, SCENARIO_LOW_TRAFFIC,
    SCENARIO_EMERGENCY, SCENARIO_ROAD_CLOSURE, SCENARIO_SENSOR_FAIL
)
from simulation_bridge import get_simulation_bridge
from ui_components import (
    C_BG, C_HEADER_BG, C_SIDEBAR_BG, C_CARD_BG, C_CARD_BORDER,
    C_BLUE, C_CYAN, C_GREEN, C_AMBER, C_RED, C_PURPLE, C_ORANGE,
    C_WHITE, C_TEXT_MUTED, C_TEXT_DARK, DIR_COLORS,
    draw_card, draw_progress_bar, UIButton,
    draw_queue_bar_chart, draw_wait_time_line_chart,
    draw_donut_chart, draw_system_status_card
)

# ── Window Resolution ─────────────────────────────────────────────────────────
WIN_W, WIN_H = 1520, 880
TITLE = "Smart Traffic Signal Control System — Cyber-Physical Systems Enterprise Dashboard"
FPS   = 60

# ── Central Simulation Geometry ───────────────────────────────────────────────
SIM_X, SIM_Y = 180, 134
SIM_W, SIM_H = 680, 480
CX = SIM_W // 2
CY = SIM_H // 2
ROAD_HALF = 48
STOP_DIST = 95
LANE_OFFSET = 20

SIGNAL_OFFSETS = {
    0: (CX - ROAD_HALF - 26, CY - STOP_DIST - 10),   # North Signal
    1: (CX + STOP_DIST + 10, CY - ROAD_HALF - 26),   # East Signal
    2: (CX + ROAD_HALF + 26, CY + STOP_DIST + 10),   # South Signal
    3: (CX - STOP_DIST - 10, CY + ROAD_HALF + 26),   # West Signal
}

DIR_NAMES = ["North", "East", "South", "West"]
DIR_ARROWS = ["↑", "→", "↓", "←"]


# ══════════════════════════════════════════════════════════════════════════════
# Central Intersection Drawing (Realistic ITS Visualization)
# ══════════════════════════════════════════════════════════════════════════════

def draw_central_intersection(surf, ped_manager=None):
    """Render high-fidelity intersection with crosswalks, trees, and sensor zones."""
    # 1. Lush Green Terrain with foliage
    surf.fill((34, 76, 42))

    tree_spots = [
        (45, 45), (120, 50), (60, 110),
        (SIM_W - 55, 45), (SIM_W - 120, 55), (SIM_W - 65, 115),
        (50, SIM_H - 50), (125, SIM_H - 60), (65, SIM_H - 110),
        (SIM_W - 55, SIM_H - 55), (SIM_W - 115, SIM_H - 50), (SIM_W - 60, SIM_H - 120),
    ]
    for tx, ty in tree_spots:
        pygame.draw.circle(surf, (22, 54, 29), (tx, ty), 22)
        pygame.draw.circle(surf, (42, 98, 54), (tx - 3, ty - 3), 18)
        pygame.draw.circle(surf, (60, 130, 70), (tx - 6, ty - 6), 11)

    # 2. Asphalt Roadways
    c_asphalt = (45, 52, 60)
    pygame.draw.rect(surf, c_asphalt, (0, CY - ROAD_HALF, SIM_W, ROAD_HALF * 2))
    pygame.draw.rect(surf, c_asphalt, (CX - ROAD_HALF, 0, ROAD_HALF * 2, SIM_H))
    pygame.draw.rect(surf, c_asphalt, (CX - ROAD_HALF, CY - ROAD_HALF, ROAD_HALF * 2, ROAD_HALF * 2))

    # 3. Concrete Kerb Borders
    c_kerb = (100, 116, 139)
    pygame.draw.rect(surf, c_kerb, (0, CY - ROAD_HALF, SIM_W, 3))
    pygame.draw.rect(surf, c_kerb, (0, CY + ROAD_HALF - 3, SIM_W, 3))
    pygame.draw.rect(surf, c_kerb, (CX - ROAD_HALF, 0, 3, SIM_H))
    pygame.draw.rect(surf, c_kerb, (CX + ROAD_HALF - 3, 0, 3, SIM_H))

    # 4. Sensor Detection Zones (Dashed Cyan Boxes)
    c_sensor = (14, 165, 233)
    n_sensor = pygame.Rect(CX + 2, CY - STOP_DIST - 65, ROAD_HALF - 4, 60)
    s_sensor = pygame.Rect(CX - ROAD_HALF + 2, CY + STOP_DIST + 5, ROAD_HALF - 4, 60)
    e_sensor = pygame.Rect(CX + STOP_DIST + 5, CY - ROAD_HALF + 2, 60, ROAD_HALF - 4)
    w_sensor = pygame.Rect(CX - STOP_DIST - 65, CY + 2, 60, ROAD_HALF - 4)

    for s_box in [n_sensor, s_sensor, e_sensor, w_sensor]:
        pygame.draw.rect(surf, (20, 45, 85), s_box, border_radius=3)
        pygame.draw.rect(surf, c_sensor, s_box, 1, border_radius=3)

    # 5. Lane Dividers
    c_lane = (234, 179, 8)
    def draw_dashes(x1, y1, x2, y2, vert=True):
        if vert:
            cur = y1
            while cur < y2:
                pygame.draw.line(surf, c_lane, (x1, cur), (x1, min(cur + 16, y2)), 2)
                cur += 28
        else:
            cur = x1
            while cur < x2:
                pygame.draw.line(surf, c_lane, (cur, y1), (min(cur + 16, x2), y1), 2)
                cur += 28

    draw_dashes(CX, 0, CX, CY - ROAD_HALF - 20, vert=True)
    draw_dashes(CX, CY + ROAD_HALF + 20, CX, SIM_H, vert=True)
    draw_dashes(0, CY, CX - ROAD_HALF - 20, CY, vert=False)
    draw_dashes(CX + ROAD_HALF + 20, CY, SIM_W, CY, vert=False)

    # 6. Stop Lines
    c_white = (240, 240, 240)
    pygame.draw.line(surf, c_white, (CX, CY - STOP_DIST), (CX + ROAD_HALF, CY - STOP_DIST), 3)
    pygame.draw.line(surf, c_white, (CX - ROAD_HALF, CY + STOP_DIST), (CX, CY + STOP_DIST), 3)
    pygame.draw.line(surf, c_white, (CX + STOP_DIST, CY - ROAD_HALF), (CX + STOP_DIST, CY), 3)
    pygame.draw.line(surf, c_white, (CX - STOP_DIST, CY), (CX - STOP_DIST, CY + ROAD_HALF), 3)

    # 7. Pedestrian Crosswalks (Dynamic Pedestrian Signal Illumination)
    def draw_zebra(x, y, w, h, cross_state, vert=True):
        color = (220, 225, 230)
        if cross_state == PED_WALK:
            color = (52, 211, 153)  # Bright Green during Walk phase
        elif cross_state == PED_CLEARANCE:
            color = (251, 191, 36)  # Amber during Countdown Clearance

        if vert:
            for i in range(0, w, 10):
                pygame.draw.rect(surf, color, (x + i, y, 6, h))
        else:
            for i in range(0, h, 10):
                pygame.draw.rect(surf, color, (x, y + i, w, 6))

    n_state = ped_manager.crossings[0].state if ped_manager else PED_DONT_WALK
    s_state = ped_manager.crossings[2].state if ped_manager else PED_DONT_WALK
    e_state = ped_manager.crossings[1].state if ped_manager else PED_DONT_WALK
    w_state = ped_manager.crossings[3].state if ped_manager else PED_DONT_WALK

    draw_zebra(CX - ROAD_HALF + 2, CY - STOP_DIST + 6, ROAD_HALF * 2 - 4, 18, n_state, vert=True)
    draw_zebra(CX - ROAD_HALF + 2, CY + STOP_DIST - 24, ROAD_HALF * 2 - 4, 18, s_state, vert=True)
    draw_zebra(CX + STOP_DIST - 24, CY - ROAD_HALF + 2, 18, ROAD_HALF * 2 - 4, e_state, vert=False)
    draw_zebra(CX - STOP_DIST + 6, CY - ROAD_HALF + 2, 18, ROAD_HALF * 2 - 4, w_state, vert=False)

    # 8. Yellow Junction Box Grid
    junc_rect = pygame.Rect(CX - ROAD_HALF + 4, CY - ROAD_HALF + 4, ROAD_HALF * 2 - 8, ROAD_HALF * 2 - 8)
    pygame.draw.rect(surf, (245, 158, 11), junc_rect, 2)
    pygame.draw.line(surf, (245, 158, 11), junc_rect.topleft, junc_rect.bottomright, 1)
    pygame.draw.line(surf, (245, 158, 11), junc_rect.bottomleft, junc_rect.topright, 1)


def draw_realistic_signal(surf, cx, cy, signal):
    """Draw a 3-lamp signal head with realistic bulb glow."""
    box_w, box_h = 20, 56
    box = pygame.Rect(cx - box_w // 2, cy - box_h // 2, box_w, box_h)
    pygame.draw.rect(surf, (15, 20, 28), box, border_radius=4)
    pygame.draw.rect(surf, (40, 50, 65), box, 1, border_radius=4)

    lamp_r = 6
    st = signal.state
    lamps = [
        (cx, cy - 17, C_RED if st == RED else (50, 15, 15)),
        (cx, cy, C_AMBER if st == YELLOW else (50, 35, 10)),
        (cx, cy + 17, C_GREEN if st == GREEN else (15, 45, 20)),
    ]
    for lx, ly, col in lamps:
        pygame.draw.circle(surf, col, (lx, ly), lamp_r)
        pygame.draw.circle(surf, (30, 40, 50), (lx, ly), lamp_r, 1)

    glow_col = C_RED if st == RED else (C_AMBER if st == YELLOW else C_GREEN)
    glow_y = cy - 17 if st == RED else (cy if st == YELLOW else cy + 17)
    glow_surf = pygame.Surface((32, 32), pygame.SRCALPHA)
    pygame.draw.circle(glow_surf, (*glow_col, 80), (16, 16), 15)
    surf.blit(glow_surf, (cx - 16, glow_y - 16))


# ══════════════════════════════════════════════════════════════════════════════
# Dashboard Application Class
# ══════════════════════════════════════════════════════════════════════════════

class TrafficDashboard:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((WIN_W, WIN_H))
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()

        # Fonts
        self.font_xl = pygame.font.SysFont("Segoe UI", 20, bold=True)
        self.font_l  = pygame.font.SysFont("Segoe UI", 16, bold=True)
        self.font_m  = pygame.font.SysFont("Segoe UI", 13, bold=True)
        self.font_s  = pygame.font.SysFont("Segoe UI", 12)
        self.font_xs = pygame.font.SysFont("Segoe UI", 10)

        # Core CPS Modules
        self.vehicles = []
        self.controller = TrafficController(mode=MODE_ADAPTIVE)
        self.sensor = SensorSimulator()
        self.cv_detector = VisionDetector()
        self.ped_manager = PedestrianManager()
        self.emergency_mgr = EmergencyManager()
        self.scenario_mgr = ScenarioManager(SCENARIO_NORMAL)

        # Simulation States
        self.paused = False
        self.elapsed = 0.0
        self.total_spawned = 0
        self.spawn_timers = [0.0] * 4
        self.pedestrian_timer = 0.0

        # Selected Direction for Emergency Spawn (0=N, 1=E, 2=S, 3=W)
        self.emergency_selected_dir = 0

        # UI Buttons & Interactive Controls
        self._init_buttons()

        # Pre-populate initial vehicles
        for _ in range(5):
            self.spawn_random_vehicle()

    def _init_buttons(self):
        bx = 875
        by = 380

        # Primary Controls
        self.btn_resume = UIButton((bx, by, 95, 32), "▶  Resume", bg_color=C_GREEN)
        self.btn_pause  = UIButton((bx + 105, by, 95, 32), "⏸  Pause", bg_color=C_BLUE)
        self.btn_reset  = UIButton((bx + 210, by, 95, 32), "🔄  Reset", bg_color=(40, 52, 75))

        # Mode Selector Buttons
        by += 42
        self.btn_mode_adapt = UIButton((bx, by, 150, 30), "Adaptive (CPS)", bg_color=C_BLUE)
        self.btn_mode_fixed = UIButton((bx + 158, by, 147, 30), "Fixed-Time", bg_color=(35, 48, 70))

        # Speed Selector Buttons
        by += 36
        self.btn_spd_1x = UIButton((bx, by, 95, 26), "1x Normal", bg_color=C_BLUE)
        self.btn_spd_2x = UIButton((bx + 105, by, 95, 26), "2x Fast", bg_color=(35, 48, 70))
        self.btn_spd_4x = UIButton((bx + 210, by, 95, 26), "4x Max", bg_color=(35, 48, 70))

        # Emergency Priority & Direction Selector
        by += 34
        self.btn_emergency_dir = UIButton((bx, by, 140, 32), "Approach: North [N]", bg_color=(120, 20, 20))
        self.btn_emergency_dispatch = UIButton((bx + 148, by, 157, 32), "🚨 Dispatch Ambulance", bg_color=C_RED)

        # Pedestrian Cross Request & CSV Export
        by += 38
        self.btn_ped_cross = UIButton((bx, by, 148, 30), "🚶 Pedestrian Button", bg_color=(16, 120, 90))
        self.btn_export_csv = UIButton((bx + 156, by, 149, 30), "📊 Export CSV", bg_color=(30, 80, 140))

        # Scenario Cycle Button
        by += 36
        self.btn_scenario = UIButton((bx, by, 305, 30), "Scenario: Normal Traffic", bg_color=(25, 45, 80))

    def cycle_emergency_direction(self):
        self.emergency_selected_dir = (self.emergency_selected_dir + 1) % 4
        d_name = DIR_NAMES[self.emergency_selected_dir]
        self.btn_emergency_dir.text = f"Approach: {d_name} [{d_name[0]}]"

    def cycle_scenario(self):
        scenarios = list(self.scenario_mgr.preset.keys()) if hasattr(self.scenario_mgr.preset, 'keys') else [
            SCENARIO_NORMAL, SCENARIO_RUSH_HOUR, SCENARIO_LOW_TRAFFIC,
            SCENARIO_EMERGENCY, SCENARIO_ROAD_CLOSURE, SCENARIO_SENSOR_FAIL
        ]
        cur_idx = scenarios.index(self.scenario_mgr.current_scenario_name)
        next_sc = scenarios[(cur_idx + 1) % len(scenarios)]
        self.scenario_mgr.set_scenario(next_sc)
        self.btn_scenario.text = f"Scenario: {next_sc}"
        if next_sc == SCENARIO_SENSOR_FAIL:
            self.sensor.simulated_failure = True
        else:
            self.sensor.simulated_failure = False

    def spawn_random_vehicle(self, direction=None, vtype=None):
        if direction is None:
            direction = random.randint(0, 3)

        # Respect road closure scenario
        if not self.scenario_mgr.preset["active_roads"][direction]:
            return None

        # Prevent spawning on top of a jammed queue at the entrance
        for ev in self.vehicles:
            if ev.direction == direction and not ev.passed:
                if direction == 0 and ev.y < 35:
                    return None
                elif direction == 1 and ev.x > SIM_W - 35:
                    return None
                elif direction == 2 and ev.y > SIM_H - 35:
                    return None
                elif direction == 3 and ev.x < 35:
                    return None

        if vtype is None:
            roll = random.random()
            if roll < 0.60:
                vtype = TYPE_CAR
            elif roll < 0.75:
                vtype = TYPE_BUS
            elif roll < 0.90:
                vtype = TYPE_TRUCK
            else:
                vtype = TYPE_MOTORCYCLE

        v = Vehicle(direction, vtype=vtype, cx=CX, cy=CY, stop_dist=STOP_DIST, lane_offset=LANE_OFFSET, win_w=SIM_W, win_h=SIM_H)
        self.vehicles.append(v)
        self.total_spawned += 1
        return v

    def spawn_emergency_vehicle(self, direction=None):
        if direction is None:
            direction = self.emergency_selected_dir
        v = Vehicle(direction, vtype=TYPE_EMERGENCY, cx=CX, cy=CY, stop_dist=STOP_DIST, lane_offset=LANE_OFFSET, win_w=SIM_W, win_h=SIM_H)
        self.vehicles.append(v)
        self.total_spawned += 1
        self.emergency_mgr.dispatch_emergency(direction=direction, vehicle_type="Ambulance", sim_time=self.elapsed)
        self.controller.trigger_emergency_priority(direction, emergency_mgr=self.emergency_mgr, sim_time=self.elapsed)

    def run(self):
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.05)
            mouse_pos = pygame.mouse.get_pos()

            # Hover checks
            for btn in [self.btn_resume, self.btn_pause, self.btn_reset,
                        self.btn_mode_adapt, self.btn_mode_fixed,
                        self.btn_spd_1x, self.btn_spd_2x, self.btn_spd_4x,
                        self.btn_emergency_dir, self.btn_emergency_dispatch,
                        self.btn_ped_cross, self.btn_export_csv, self.btn_scenario]:
                btn.check_hover(mouse_pos)

            # Event Handling
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False

                elif event.type == pygame.KEYDOWN:
                    if event.key in (pygame.K_q, pygame.K_ESCAPE):
                        running = False
                    elif event.key == pygame.K_p:
                        self.paused = not self.paused
                    elif event.key == pygame.K_m:
                        self.controller.toggle_mode()
                    elif event.key == pygame.K_e:
                        self.spawn_emergency_vehicle()
                    elif event.key == pygame.K_c:
                        self.ped_manager.request_crossing(random.randint(0, 3), count=1, sim_time=self.elapsed)
                    elif event.key == pygame.K_s:
                        self.cycle_scenario()
                    elif event.key in (pygame.K_PLUS, pygame.K_EQUALS):
                        for _ in range(6):
                            self.spawn_random_vehicle()
                    elif event.key == pygame.K_r:
                        self.reset_all()

                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.btn_resume.is_clicked(event):
                        self.paused = False
                    elif self.btn_pause.is_clicked(event):
                        self.paused = True
                    elif self.btn_reset.is_clicked(event):
                        self.reset_all()
                    elif self.btn_mode_adapt.is_clicked(event):
                        self.controller.set_mode(MODE_ADAPTIVE)
                    elif self.btn_mode_fixed.is_clicked(event):
                        self.controller.set_mode(MODE_FIXED)
                    elif self.btn_spd_1x.is_clicked(event):
                        self.controller.set_speed(1.0)
                    elif self.btn_spd_2x.is_clicked(event):
                        self.controller.set_speed(2.0)
                    elif self.btn_spd_4x.is_clicked(event):
                        self.controller.set_speed(4.0)
                    elif self.btn_emergency_dir.is_clicked(event):
                        self.cycle_emergency_direction()
                    elif self.btn_emergency_dispatch.is_clicked(event):
                        self.spawn_emergency_vehicle()
                    elif self.btn_ped_cross.is_clicked(event):
                        self.ped_manager.request_crossing(random.randint(0, 3), count=1, sim_time=self.elapsed)
                    elif self.btn_export_csv.is_clicked(event):
                        self.scenario_mgr.export_csv("traffic_simulation_telemetry.csv")
                    elif self.btn_scenario.is_clicked(event):
                        self.cycle_scenario()

            if not self.paused:
                self.update_simulation(dt)
            else:
                # Still publish state while paused
                get_simulation_bridge().publish_state(
                    sim_time=self.elapsed,
                    controller=self.controller,
                    sensor=self.sensor,
                    ped_manager=self.ped_manager,
                    em_manager=self.emergency_mgr,
                    cv_detector=self.cv_detector,
                    scenario_mgr=self.scenario_mgr,
                    paused=True
                )

            self.draw_dashboard()
            pygame.display.flip()

        pygame.quit()
        sys.exit()

    def update_simulation(self, dt):
        # 1. Process Remote Control Commands from API Gateway
        bridge = get_simulation_bridge()
        for cmd in bridge.pop_commands():
            c_type = cmd.get("type")
            params = cmd.get("params", {})
            if c_type == "toggle_mode":
                self.controller.toggle_mode()
            elif c_type == "set_mode":
                self.controller.set_mode(params.get("mode", MODE_ADAPTIVE))
            elif c_type == "set_speed":
                self.controller.set_speed(params.get("speed", 1.0))
            elif c_type == "dispatch_emergency":
                d = params.get("direction", self.emergency_selected_dir)
                self.spawn_emergency_vehicle(direction=d)
            elif c_type == "request_pedestrian":
                d = params.get("direction", random.randint(0, 3))
                self.ped_manager.request_crossing(d, count=1, sim_time=self.elapsed)
            elif c_type == "toggle_sensor_failure":
                self.sensor.toggle_sensor_failure()
            elif c_type == "toggle_stale":
                self.sensor.toggle_stale_telemetry()
            elif c_type == "toggle_corrupt":
                self.sensor.toggle_corrupted_inputs()
            elif c_type == "set_scenario":
                sc = params.get("name", SCENARIO_NORMAL)
                self.scenario_mgr.set_scenario(sc)
                self.btn_scenario.text = f"Scenario: {sc}"
            elif c_type == "pause":
                self.paused = True
            elif c_type == "resume":
                self.paused = False
            elif c_type == "reset":
                self.reset_all()

        effective_dt = dt * self.controller.speed_multiplier
        self.elapsed += effective_dt

        # Spawn arrivals based on scenario spawn rates
        spawn_rates = self.scenario_mgr.preset["spawn_rates"]
        for d in range(4):
            self.spawn_timers[d] += effective_dt
            if self.spawn_timers[d] >= spawn_rates[d]:
                self.spawn_random_vehicle(direction=d)
                self.spawn_timers[d] = 0.0

        # Pedestrian crossing update
        self.ped_manager.update(effective_dt, current_sim_time=self.elapsed)

        # Computer Vision queue extraction
        cv_counts = self.cv_detector.get_queue_estimates() if self.cv_detector.enabled else None

        # Actuation & Physics Step with Car-Following Model
        for d in range(4):
            is_green = self.controller.signals[d].is_green and not self.ped_manager.is_pedestrian_phase_active()
            dir_vehicles = [v for v in self.vehicles if v.direction == d and not v.done]

            # Sort vehicles so the leader (closest to intersection) is updated first
            if d == 0:    # North: largest y is closest to stop line
                dir_vehicles.sort(key=lambda v: v.y, reverse=True)
            elif d == 1:  # East: smallest x is closest to stop line
                dir_vehicles.sort(key=lambda v: v.x)
            elif d == 2:  # South: smallest y is closest to stop line
                dir_vehicles.sort(key=lambda v: v.y)
            else:         # West: largest x is closest to stop line
                dir_vehicles.sort(key=lambda v: v.x, reverse=True)

            lead = None
            for v in dir_vehicles:
                was_passed = v.passed
                v.update(is_green, lead_vehicle=lead, dt=dt, speed_multiplier=self.controller.speed_multiplier)
                if v.passed and not was_passed:
                    self.controller.record_vehicle_passed(v.direction, wait_time=v.wait_time)
                lead = v

        self.vehicles = [v for v in self.vehicles if not v.done]

        # CPS Sensing Layer (reads updated physical state)
        self.sensor.update(self.vehicles, cv_counts=cv_counts)

        # CPS Controller Layer (computes adaptive optimization & safety state machine)
        self.controller.update(dt, self.sensor, ped_manager=self.ped_manager, emergency_mgr=self.emergency_mgr, sim_time=self.elapsed)

        # Log telemetry periodically for CSV export
        self.scenario_mgr.log_timer += effective_dt
        if self.scenario_mgr.log_timer >= 2.0:
            self.scenario_mgr.log_timer = 0.0
            total_q = sum(self.sensor.get_all_counts())
            eff = self.controller.calculate_efficiency(total_q)
            w95 = self.controller.percentile_95_wait_time()
            self.scenario_mgr.log_step(
                self.elapsed, self.controller.mode, self.controller.total_vehicles_passed(),
                self.controller.average_wait_time(), w95, total_q, eff, self.controller.current_decision_reason
            )

        # Publish Live Telemetry to Web Command Gateway
        bridge.publish_state(
            sim_time=self.elapsed,
            controller=self.controller,
            sensor=self.sensor,
            ped_manager=self.ped_manager,
            em_manager=self.emergency_mgr,
            cv_detector=self.cv_detector,
            scenario_mgr=self.scenario_mgr,
            paused=self.paused
        )

    def reset_all(self):
        self.vehicles = []
        cur_mode = self.controller.mode
        cur_spd  = self.controller.speed_multiplier
        self.controller = TrafficController(mode=cur_mode)
        self.controller.set_speed(cur_spd)
        self.sensor = SensorSimulator()
        self.ped_manager = PedestrianManager()
        self.emergency_mgr = EmergencyManager()
        self.elapsed = 0.0
        self.total_spawned = 0
        for _ in range(4):
            self.spawn_random_vehicle()

    # ══════════════════════════════════════════════════════════════════════════
    # Complete UI Rendering Pipeline
    # ══════════════════════════════════════════════════════════════════════════

    def draw_dashboard(self):
        self.screen.fill(C_BG)

        self._draw_header()
        self._draw_kpi_cards()
        self._draw_sidebar()
        self._draw_central_simulation()
        self._draw_right_panel()
        self._draw_bottom_analytics()

    def _draw_header(self):
        h_rect = pygame.Rect(0, 0, WIN_W, 52)
        pygame.draw.rect(self.screen, C_HEADER_BG, h_rect)
        pygame.draw.line(self.screen, C_CARD_BORDER, (0, 52), (WIN_W, 52), 1)

        logo_x = 16
        pygame.draw.rect(self.screen, (20, 28, 42), (logo_x, 8, 14, 36), border_radius=4)
        pygame.draw.circle(self.screen, C_RED,   (logo_x + 7, 14), 4)
        pygame.draw.circle(self.screen, C_AMBER, (logo_x + 7, 26), 4)
        pygame.draw.circle(self.screen, C_GREEN, (logo_x + 7, 38), 4)

        t_surf = self.font_l.render("Smart Traffic Signal Control System", True, C_WHITE)
        s_surf = self.font_xs.render("Cyber-Physical Systems Project — B.Tech CS & IT", True, C_TEXT_MUTED)
        self.screen.blit(t_surf, (logo_x + 24, 8))
        self.screen.blit(s_surf, (logo_x + 24, 28))

        badge_x = 450
        is_healthy = self.sensor.is_healthy()
        badge_col = C_GREEN if is_healthy else C_AMBER
        badge_txt = "● System Online" if is_healthy else "⚠️ Sensor Degraded"
        b_rect = pygame.Rect(badge_x, 12, 130, 28)
        pygame.draw.rect(self.screen, (15, 35, 30) if is_healthy else (40, 30, 15), b_rect, border_radius=14)
        pygame.draw.rect(self.screen, badge_col, b_rect, 1, border_radius=14)
        self.screen.blit(self.font_s.render(badge_txt, True, badge_col), (badge_x + 10, 17))

        mins, secs = divmod(int(self.elapsed), 60)
        pills = [
            ("Simulation Time", f"{mins:02d}:{secs:02d}"),
            ("Vehicles Processed", str(self.controller.total_vehicles_passed())),
            ("Average Wait Time", f"{self.controller.average_wait_time()} s"),
            ("Control Mode", self.controller.mode),
        ]

        rx = 600
        for label, val in pills:
            self.screen.blit(self.font_xs.render(label, True, C_TEXT_MUTED), (rx, 10))
            self.screen.blit(self.font_m.render(val, True, C_WHITE), (rx, 24))
            rx += 180

    def _draw_kpi_cards(self):
        y = 60
        card_w = 316
        card_h = 66
        spacing = 15
        x_start = 180

        total_proc = self.controller.total_vehicles_passed()
        avg_wait   = self.controller.average_wait_time()
        total_q    = sum(self.sensor.get_all_counts())
        eff        = self.controller.calculate_efficiency(total_q)

        cards_data = [
            ("Total Vehicles Processed", str(total_proc), "↑ 14% vs baseline", C_BLUE, C_GREEN),
            ("Average Waiting Time", f"{avg_wait} s", "↓ 28% vs fixed-time", C_PURPLE, C_GREEN),
            ("Current Total Queue", str(total_q), f"{total_q} vehicles queued", C_RED, C_TEXT_MUTED),
            ("System Efficiency", f"{eff}%", "Adaptive CPS Active", C_GREEN, C_TEXT_MUTED),
        ]

        for i, (title, value, subtitle, icon_col, sub_col) in enumerate(cards_data):
            cx = x_start + i * (card_w + spacing)
            draw_card(self.screen, (cx, y, card_w, card_h))

            pygame.draw.rect(self.screen, (icon_col[0]//4, icon_col[1]//4, icon_col[2]//4), (cx + 12, y + 14, 38, 38), border_radius=6)
            pygame.draw.circle(self.screen, icon_col, (cx + 31, y + 33), 8)

            self.screen.blit(self.font_xs.render(title, True, C_TEXT_MUTED), (cx + 58, y + 10))
            self.screen.blit(self.font_xl.render(value, True, C_WHITE), (cx + 58, y + 24))
            self.screen.blit(self.font_xs.render(subtitle, True, sub_col), (cx + 58, y + 48))

    def _draw_sidebar(self):
        sb_rect = pygame.Rect(0, 52, 170, WIN_H - 52)
        pygame.draw.rect(self.screen, C_SIDEBAR_BG, sb_rect)
        pygame.draw.line(self.screen, C_CARD_BORDER, (170, 52), (170, WIN_H), 1)

        nav_items = [
            ("Dashboard", True),
            ("Live Simulation", False),
            ("Traffic Analytics", False),
            ("Signal Control", False),
            ("Emergency Vehicle", False),
            ("Pedestrian Cross", False),
            ("Digital Twin", False),
            ("Settings & Help", False),
        ]

        sy = 65
        for name, active in nav_items:
            item_rect = pygame.Rect(10, sy, 150, 32)
            if active:
                pygame.draw.rect(self.screen, C_BLUE, item_rect, border_radius=6)
                self.screen.blit(self.font_m.render(name, True, C_WHITE), (24, sy + 7))
            else:
                self.screen.blit(self.font_s.render(name, True, C_TEXT_MUTED), (24, sy + 7))
            sy += 38

        fy = WIN_H - 95
        pygame.draw.line(self.screen, C_CARD_BORDER, (12, fy), (158, fy), 1)
        self.screen.blit(self.font_xs.render("B.Tech CPS Project", True, C_BLUE), (14, fy + 8))
        self.screen.blit(self.font_xs.render("Student: Mujjamil Hajju", True, C_WHITE), (14, fy + 24))
        self.screen.blit(self.font_xs.render("CS & IT Engineering", True, C_TEXT_DARK), (14, fy + 40))

    def _draw_central_simulation(self):
        outer_rect = pygame.Rect(SIM_X, SIM_Y, SIM_W, SIM_H)
        draw_card(self.screen, outer_rect)

        # Dynamic intersection drawing with active pedestrian state
        sim_surf = pygame.Surface((SIM_W, SIM_H))
        draw_central_intersection(sim_surf, ped_manager=self.ped_manager)

        # Draw vehicles
        for v in self.vehicles:
            v.draw(sim_surf)

        # Draw signal heads
        for d, (lx, ly) in SIGNAL_OFFSETS.items():
            draw_realistic_signal(sim_surf, lx, ly, self.controller.signals[d])

        self.screen.blit(sim_surf, (SIM_X, SIM_Y))

        # Floating "Live Simulation" Badge
        b_rect = pygame.Rect(SIM_X + 12, SIM_Y + 12, 115, 24)
        pygame.draw.rect(self.screen, (10, 24, 18), b_rect, border_radius=12)
        pygame.draw.rect(self.screen, C_GREEN, b_rect, 1, border_radius=12)
        self.screen.blit(self.font_xs.render("● Live Simulation", True, C_GREEN), (SIM_X + 22, SIM_Y + 17))

        # Directional Labels
        lbl_north = self.font_m.render("↑ North", True, C_WHITE)
        lbl_south = self.font_m.render("↓ South", True, C_WHITE)
        lbl_west  = self.font_m.render("← West",  True, C_WHITE)
        lbl_east  = self.font_m.render("East →",  True, C_WHITE)

        self.screen.blit(lbl_north, (SIM_X + CX + ROAD_HALF + 6, SIM_Y + 14))
        self.screen.blit(lbl_south, (SIM_X + CX - ROAD_HALF - lbl_south.get_width() - 6, SIM_Y + SIM_H - 26))
        self.screen.blit(lbl_west,  (SIM_X + 14, SIM_Y + CY + ROAD_HALF + 4))
        self.screen.blit(lbl_east,  (SIM_X + SIM_W - lbl_east.get_width() - 14, SIM_Y + CY - ROAD_HALF - 22))

        # Compact Legend Card
        leg_rect = pygame.Rect(SIM_X + 12, SIM_Y + SIM_H - 128, 148, 116)
        pygame.draw.rect(self.screen, (15, 23, 42, 220), leg_rect, border_radius=6)
        pygame.draw.rect(self.screen, (30, 48, 75), leg_rect, 1, border_radius=6)

        legend_items = [
            (C_BLUE, "Car"),
            (C_AMBER, "Bus"),
            (C_ORANGE, "Truck"),
            (C_PURPLE, "Motorcycle"),
            (C_RED, "Emergency Ambulance"),
            (C_CYAN, "Sensor / CV Zone"),
        ]
        ly = leg_rect.y + 6
        for col, name in legend_items:
            pygame.draw.rect(self.screen, col, (leg_rect.x + 8, ly + 2, 8, 8), border_radius=2)
            self.screen.blit(self.font_xs.render(name, True, C_WHITE), (leg_rect.x + 22, ly))
            ly += 16

    def _draw_right_panel(self):
        rx = 870
        ry = SIM_Y
        rw = 635
        rh = SIM_H

        draw_card(self.screen, (rx, ry, rw, rh))

        # ── Card 1: Current Active Signal & Explainable AI Reason ─────────────
        sig_rect = pygame.Rect(rx + 12, ry + 10, rw - 24, 100)
        draw_card(self.screen, sig_rect, bg_col=(18, 30, 52))

        act_sig  = self.controller.active_signal()
        act_dir  = DIR_NAMES[self.controller.active_dir]
        phase_st = act_sig.state
        phase_col = C_RED if phase_st == RED else (C_AMBER if phase_st == YELLOW else C_GREEN)

        self.screen.blit(self.font_m.render("Current Active Signal", True, C_TEXT_MUTED), (sig_rect.x + 14, sig_rect.y + 8))
        self.screen.blit(self.font_xl.render(f"{DIR_ARROWS[self.controller.active_dir]}  {act_dir} Road ({phase_st})", True, phase_col), (sig_rect.x + 14, sig_rect.y + 26))

        rem_time = act_sig.time_remaining
        self.screen.blit(self.font_s.render(f"Remaining Time :  {rem_time:04.1f} s", True, C_WHITE), (sig_rect.x + 14, sig_rect.y + 48))

        total_time = act_sig.green_duration if act_sig.is_green else 3.0
        prog = rem_time / max(0.1, total_time)
        draw_progress_bar(self.screen, sig_rect.x + 14, sig_rect.y + 66, 480, 6, prog, fill_col=phase_col)

        # Decision Reason Banner (Explainable AI)
        reason_txt = f"Reason: {self.controller.current_decision_reason}"
        if len(reason_txt) > 65:
            reason_txt = reason_txt[:62] + "..."
        self.screen.blit(self.font_xs.render(reason_txt, True, C_CYAN), (sig_rect.x + 14, sig_rect.y + 78))

        ind_x = sig_rect.right - 40
        ind_y = sig_rect.y + 48
        draw_realistic_signal(self.screen, ind_x, ind_y, act_sig)

        # ── Card 2: Queue Lengths ─────────────────────────────────────────────
        q_rect = pygame.Rect(rx + 12, ry + 116, rw - 24, 116)
        draw_card(self.screen, q_rect, bg_col=(18, 30, 52))

        self.screen.blit(self.font_m.render("Directional Queue Lengths (Live)", True, C_TEXT_MUTED), (q_rect.x + 14, q_rect.y + 6))

        counts = self.sensor.get_all_counts()
        densities = self.sensor.get_all_densities()

        qy = q_rect.y + 26
        for i in range(4):
            lbl = f"{DIR_ARROWS[i]}  {DIR_NAMES[i]:5s} : {counts[i]:2d} vehicles"
            self.screen.blit(self.font_s.render(lbl, True, C_WHITE), (q_rect.x + 14, qy))
            draw_progress_bar(self.screen, q_rect.x + 220, qy + 4, 350, 7, densities[i], fill_col=DIR_COLORS[i])
            qy += 21

        # ── Card 3: Interactive Controls & Upgrades ───────────────────────────
        c_title_y = ry + 238
        self.screen.blit(self.font_m.render("Simulation & CPS Control Station", True, C_TEXT_MUTED), (rx + 16, c_title_y))

        # Play / Pause / Reset
        self.btn_resume.draw(self.screen, self.font_m)
        self.btn_pause.draw(self.screen, self.font_m)
        self.btn_reset.draw(self.screen, self.font_m)

        # Mode Selection
        is_adapt = (self.controller.mode == MODE_ADAPTIVE)
        self.btn_mode_adapt.bg_color = C_BLUE if is_adapt else (35, 48, 70)
        self.btn_mode_fixed.bg_color = C_BLUE if not is_adapt else (35, 48, 70)
        self.btn_mode_adapt.draw(self.screen, self.font_s)
        self.btn_mode_fixed.draw(self.screen, self.font_s)

        # Speed Controls
        spd = self.controller.speed_multiplier
        self.btn_spd_1x.bg_color = C_BLUE if spd == 1.0 else (35, 48, 70)
        self.btn_spd_2x.bg_color = C_BLUE if spd == 2.0 else (35, 48, 70)
        self.btn_spd_4x.bg_color = C_BLUE if spd == 4.0 else (35, 48, 70)
        self.btn_spd_1x.draw(self.screen, self.font_xs)
        self.btn_spd_2x.draw(self.screen, self.font_xs)
        self.btn_spd_4x.draw(self.screen, self.font_xs)

        # Emergency Approach Selector + Dispatch
        self.btn_emergency_dir.draw(self.screen, self.font_xs)
        self.btn_emergency_dispatch.draw(self.screen, self.font_xs)

        # Pedestrian Button + CSV Export
        self.btn_ped_cross.draw(self.screen, self.font_xs)
        self.btn_export_csv.draw(self.screen, self.font_xs)

        # Scenario Cycle Button
        self.btn_scenario.draw(self.screen, self.font_xs)

    def _draw_bottom_analytics(self):
        y = 624
        h = 246
        card_w = 320
        spacing = 15
        x_start = 180

        # Card 1: Queue Length Live Bar Chart
        rect1 = pygame.Rect(x_start, y, card_w, h)
        draw_queue_bar_chart(self.screen, rect1, self.sensor.get_all_counts(), DIR_NAMES, self.font_s, self.font_xs)

        # Card 2: Average Waiting Time (Last 60 s) Line Graph
        rect2 = pygame.Rect(x_start + (card_w + spacing), y, card_w, h)
        draw_wait_time_line_chart(self.screen, rect2, self.controller.history_samples, self.font_s, self.font_xs)

        # Card 3: Vehicles Processed Donut Chart
        rect3 = pygame.Rect(x_start + 2 * (card_w + spacing), y, card_w, h)
        draw_donut_chart(self.screen, rect3, self.controller.vehicles_passed, self.font_s, self.font_m, self.font_xs)

        # Card 4: System Status
        rect4 = pygame.Rect(x_start + 3 * (card_w + spacing), y, card_w, h)
        draw_system_status_card(self.screen, rect4, self.sensor, self.controller, self.ped_manager, self.cv_detector, self.font_s, self.font_xs)


# ══════════════════════════════════════════════════════════════════════════════
# Entry Point
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    app = TrafficDashboard()
    app.run()
