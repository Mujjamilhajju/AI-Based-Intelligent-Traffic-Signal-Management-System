"""
ui_components.py
----------------
Enterprise UI Components for Intelligent Transportation Systems Dashboard.
Renders high-contrast dark navy cards, interactive buttons, vector icons,
and live charts (Line Graph, Bar Chart, Donut/Ring Chart, Progress Bars).
Includes Explainable AI (XAI) decision banners, pedestrian countdown badges,
and Digital Twin scenario selectors.
"""

import pygame
import math

# ── Color Palette (Dark Navy & Cyber-Physical Blue) ───────────────────────────
C_BG          = (10, 16, 30)       # Deep Navy Canvas
C_HEADER_BG   = (13, 22, 40)       # Top Navigation Bar
C_SIDEBAR_BG  = (9, 15, 28)        # Left Navigation Rail
C_CARD_BG     = (16, 27, 48)       # Metric Cards
C_CARD_BORDER = (28, 44, 75)       # Subtle Card Border
C_CARD_HOVER  = (22, 36, 64)

# Vibrant Accent Colors
C_BLUE        = (59, 130, 246)
C_CYAN        = (14, 165, 233)
C_GREEN       = (34, 197, 94)
C_AMBER       = (245, 158, 11)
C_RED         = (239, 68, 68)
C_PURPLE      = (168, 85, 247)
C_ORANGE      = (249, 115, 22)
C_WHITE       = (248, 250, 252)
C_TEXT_MUTED  = (148, 163, 184)
C_TEXT_DARK   = (100, 116, 139)

DIR_COLORS = [
    (59, 130, 246),   # North: Blue
    (239, 68, 68),    # East: Red
    (34, 197, 94),    # South: Green
    (249, 115, 22),   # West: Orange
]


def draw_card(surface, rect, bg_col=C_CARD_BG, border_col=C_CARD_BORDER, radius=8):
    """Render a modern rounded card with high-precision border."""
    pygame.draw.rect(surface, bg_col, rect, border_radius=radius)
    if border_col:
        pygame.draw.rect(surface, border_col, rect, 1, border_radius=radius)


class UIButton:
    """Interactive button with hover states, icon support, and callback click."""
    def __init__(self, rect, text, bg_color=C_BLUE, text_color=C_WHITE, radius=6, icon=None):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.bg_color = bg_color
        self.text_color = text_color
        self.radius = radius
        self.icon = icon
        self.is_hovered = False
        self.is_active = False

    def check_hover(self, mouse_pos):
        self.is_hovered = self.rect.collidepoint(mouse_pos)
        return self.is_hovered

    def is_clicked(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            return self.rect.collidepoint(event.pos)
        return False

    def draw(self, surface, font):
        bg = self.bg_color
        if self.is_hovered:
            bg = tuple(min(255, int(c * 1.15)) for c in self.bg_color)

        pygame.draw.rect(surface, bg, self.rect, border_radius=self.radius)
        if self.is_active:
            pygame.draw.rect(surface, C_WHITE, self.rect, 2, border_radius=self.radius)

        txt_surf = font.render(self.text, True, self.text_color)
        tx = self.rect.centerx - txt_surf.get_width() // 2
        ty = self.rect.centery - txt_surf.get_height() // 2
        surface.blit(txt_surf, (tx, ty))


def draw_progress_bar(surface, x, y, width, height, progress, fill_col=C_BLUE, bg_col=(30, 41, 59), radius=4):
    """Draw smooth rounded progress bar."""
    bg_rect = pygame.Rect(x, y, width, height)
    pygame.draw.rect(surface, bg_col, bg_rect, border_radius=radius)
    fill_w = max(0, min(width, int(width * progress)))
    if fill_w > 0:
        fill_rect = pygame.Rect(x, y, fill_w, height)
        pygame.draw.rect(surface, fill_col, fill_rect, border_radius=radius)


# ── Chart 1: Queue Length Live Bar Chart ──────────────────────────────────────
def draw_queue_bar_chart(surface, rect, counts, labels, font_s, font_xs):
    draw_card(surface, rect)
    padding = 12
    cx, cy = rect.x + padding, rect.y + padding
    cw, ch = rect.width - padding * 2, rect.height - padding * 2

    t_surf = font_s.render("Queue Length by Direction", True, C_WHITE)
    surface.blit(t_surf, (cx, cy))

    chart_y = cy + 24
    chart_h = ch - 40
    bar_w = 26
    spacing = cw // 4
    max_val = max(12, max(counts) + 3)

    for i in range(3):
        gy = chart_y + chart_h - int((chart_h / 2) * i)
        val = int((max_val / 2) * i)
        pygame.draw.line(surface, (25, 38, 62), (cx + 20, gy), (cx + cw - 10, gy), 1)
        lbl = font_xs.render(str(val), True, C_TEXT_DARK)
        surface.blit(lbl, (cx, gy - 7))

    for i in range(4):
        bx = cx + 32 + i * spacing
        val = counts[i]
        bh = int((val / max_val) * chart_h)
        by = chart_y + chart_h - bh

        col = DIR_COLORS[i]
        bar_rect = pygame.Rect(bx, by, bar_w, bh)
        pygame.draw.rect(surface, col, bar_rect, border_top_left_radius=4, border_top_right_radius=4)

        v_surf = font_xs.render(str(val), True, C_WHITE)
        surface.blit(v_surf, (bx + bar_w // 2 - v_surf.get_width() // 2, by - 14))

        d_surf = font_xs.render(labels[i], True, C_TEXT_MUTED)
        surface.blit(d_surf, (bx + bar_w // 2 - d_surf.get_width() // 2, chart_y + chart_h + 4))


# ── Chart 2: Average Waiting Time Line Graph ─────────────────────────────────
def draw_wait_time_line_chart(surface, rect, history, font_s, font_xs):
    draw_card(surface, rect)
    padding = 12
    cx, cy = rect.x + padding, rect.y + padding
    cw, ch = rect.width - padding * 2, rect.height - padding * 2

    t_surf = font_s.render("Average Waiting Time (Last 60 s)", True, C_WHITE)
    surface.blit(t_surf, (cx, cy))

    leg_x = cx + cw - 170
    pygame.draw.line(surface, C_GREEN, (leg_x, cy + 6), (leg_x + 14, cy + 6), 2)
    surface.blit(font_xs.render("Adaptive (CPS)", True, C_GREEN), (leg_x + 18, cy))

    pygame.draw.line(surface, C_RED, (leg_x + 95, cy + 6), (leg_x + 109, cy + 6), 2)
    surface.blit(font_xs.render("Fixed-Time", True, C_RED), (leg_x + 113, cy))

    chart_y = cy + 24
    chart_h = ch - 40
    chart_w = cw - 30
    plot_x = cx + 24

    for v in [0, 10, 20, 30]:
        gy = chart_y + chart_h - int((v / 30.0) * chart_h)
        pygame.draw.line(surface, (25, 38, 62), (plot_x, gy), (plot_x + chart_w, gy), 1)
        lbl = font_xs.render(str(v), True, C_TEXT_DARK)
        surface.blit(lbl, (cx, gy - 6))

    surface.blit(font_xs.render("0", True, C_TEXT_DARK), (plot_x, chart_y + chart_h + 3))
    surface.blit(font_xs.render("30", True, C_TEXT_DARK), (plot_x + chart_w // 2 - 6, chart_y + chart_h + 3))
    surface.blit(font_xs.render("60 s", True, C_TEXT_DARK), (plot_x + chart_w - 18, chart_y + chart_h + 3))

    if len(history) >= 2:
        pts_adaptive = []
        pts_fixed = []
        for idx, item in enumerate(history):
            px = plot_x + int((idx / 60.0) * chart_w)
            y_a = chart_y + chart_h - int((min(30, item["adaptive"]) / 30.0) * chart_h)
            y_f = chart_y + chart_h - int((min(30, item["fixed"]) / 30.0) * chart_h)
            pts_adaptive.append((px, y_a))
            pts_fixed.append((px, y_f))

        if len(pts_fixed) >= 2:
            pygame.draw.lines(surface, C_RED, False, pts_fixed, 2)
        if len(pts_adaptive) >= 2:
            pygame.draw.lines(surface, C_GREEN, False, pts_adaptive, 2)
            pygame.draw.circle(surface, C_GREEN, pts_adaptive[-1], 3)


# ── Chart 3: Vehicles Processed Donut Chart ───────────────────────────────────
def draw_donut_chart(surface, rect, passed_counts, font_s, font_m, font_xs):
    draw_card(surface, rect)
    padding = 12
    cx, cy = rect.x + padding, rect.y + padding
    cw, ch = rect.width - padding * 2, rect.height - padding * 2

    t_surf = font_s.render("Vehicles Processed", True, C_WHITE)
    surface.blit(t_surf, (cx, cy))

    total = sum(passed_counts)
    total_safe = max(1, total)

    donut_cx = cx + 55
    donut_cy = cy + 62
    outer_r  = 42
    inner_r  = 28

    angles = [(c / total_safe) * 360 for c in passed_counts]
    cur_ang = -90

    for i in range(4):
        ang_span = angles[i]
        if ang_span <= 0:
            continue
        steps = max(3, int(ang_span / 4))
        pts_outer = []
        pts_inner = []
        for s in range(steps + 1):
            rad = math.radians(cur_ang + (ang_span * s / steps))
            pts_outer.append((donut_cx + outer_r * math.cos(rad), donut_cy + outer_r * math.sin(rad)))
            pts_inner.append((donut_cx + inner_r * math.cos(rad), donut_cy + inner_r * math.sin(rad)))
        poly_pts = pts_outer + pts_inner[::-1]
        if len(poly_pts) >= 3:
            pygame.draw.polygon(surface, DIR_COLORS[i], poly_pts)
        cur_ang += ang_span

    pygame.draw.circle(surface, C_CARD_BG, (donut_cx, donut_cy), inner_r)

    tot_surf = font_s.render(str(total), True, C_WHITE)
    lbl_surf = font_xs.render("Total", True, C_TEXT_MUTED)
    surface.blit(tot_surf, (donut_cx - tot_surf.get_width() // 2, donut_cy - 12))
    surface.blit(lbl_surf, (donut_cx - lbl_surf.get_width() // 2, donut_cy + 2))

    leg_x = cx + 115
    leg_y = cy + 28
    dir_names = ["North", "East", "South", "West"]
    for i in range(4):
        pygame.draw.rect(surface, DIR_COLORS[i], (leg_x, leg_y + i * 18 + 2, 8, 8), border_radius=2)
        n_lbl = font_xs.render(f"{dir_names[i]}:", True, C_TEXT_MUTED)
        surface.blit(n_lbl, (leg_x + 14, leg_y + i * 18))
        c_lbl = font_xs.render(str(passed_counts[i]), True, C_WHITE)
        surface.blit(c_lbl, (leg_x + 58, leg_y + i * 18))


# ── Chart 4: System Subsystem Health Status ───────────────────────────────────
def draw_system_status_card(surface, rect, sensor, controller, ped_manager, cv_detector, font_s, font_xs):
    draw_card(surface, rect)
    padding = 12
    cx, cy = rect.x + padding, rect.y + padding

    surface.blit(font_s.render("System Status & Health", True, C_WHITE), (cx, cy))
    cy += 24

    statuses = [
        ("Sensors", "Online" if not sensor.simulated_failure else "Degraded", C_GREEN if not sensor.simulated_failure else C_RED),
        ("Camera (CV/YOLO)", "Active" if cv_detector.enabled else "Simulated", C_GREEN if cv_detector.enabled else C_CYAN),
        ("Controller", "Running" if not controller.fallback_active else "Fallback", C_GREEN if not controller.fallback_active else C_AMBER),
        ("Pedestrian Walk", "ACTIVE" if ped_manager.is_pedestrian_phase_active() else "CLEAR", C_AMBER if ped_manager.is_pedestrian_phase_active() else C_TEXT_MUTED),
        ("Emergency Priority", "ACTIVE" if controller.emergency_mode else "OFF", C_RED if controller.emergency_mode else C_TEXT_MUTED),
    ]

    for label, val, col in statuses:
        surface.blit(font_xs.render(label, True, C_TEXT_MUTED), (cx, cy))
        dot_x = rect.right - padding - 75
        pygame.draw.circle(surface, col, (dot_x, cy + 6), 4)
        v_surf = font_xs.render(val, True, col)
        surface.blit(v_surf, (dot_x + 8, cy))
        cy += 17
