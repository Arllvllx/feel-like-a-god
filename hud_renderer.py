"""Procedural OpenCV rendering for the Mark 85 repulsor HUD."""

import math

import cv2
import numpy as np

from config import (
    DIM_CYAN,
    HUD_RADIUS_PALM_SCALE,
    MAX_HUD_RADIUS,
    MIN_HUD_RADIUS,
    PALETTES,
    PANEL_BG,
    REALITY_BEND_MAX_RADIUS,
    REALITY_BEND_MIN_RADIUS,
    REALITY_BEND_PALM_RADIUS_SCALE,
    REALITY_BEND_RADIUS_SCALE,
    REALITY_BEND_SPEED,
    REALITY_BEND_STRENGTH,
)
from effects import HudEffects, PullRectangleEffect
from tracker import PalmData


def _scaled_color(base, amount: float):
    return tuple(int(channel * amount) for channel in base)


def apply_reality_bend(
    frame: np.ndarray,
    center: tuple[int, int],
    palm_size: float,
    elapsed: float,
    strength: float = 1.0,
) -> np.ndarray:
    """Apply a subtle animated refraction to a small area around the palm."""
    if strength <= 0:
        return frame

    height, width = frame.shape[:2]
    radius = int(
        max(
            REALITY_BEND_MIN_RADIUS,
            min(REALITY_BEND_MAX_RADIUS, palm_size * REALITY_BEND_RADIUS_SCALE),
        )
    )
    left = max(0, center[0] - radius)
    right = min(width, center[0] + radius + 1)
    top = max(0, center[1] - radius)
    bottom = min(height, center[1] + radius + 1)
    if right <= left or bottom <= top:
        return frame

    local_center_x = center[0] - left
    local_center_y = center[1] - top
    yy, xx = np.mgrid[top:bottom, left:right].astype(np.float32)
    dx = xx - center[0]
    dy = yy - center[1]
    distance = np.sqrt(dx * dx + dy * dy)
    normalized_radius = distance / radius
    envelope = np.clip(1.0 - normalized_radius, 0.0, 1.0) ** 2
    phase = elapsed * REALITY_BEND_SPEED
    ripple = (
        np.sin(normalized_radius * 18.0 - phase)
        * REALITY_BEND_STRENGTH
        * strength
    )
    safe_distance = np.maximum(distance, 1.0)
    map_x = local_center_x + dx + (dx / safe_distance) * ripple * envelope
    map_y = local_center_y + dy + (dy / safe_distance) * ripple * envelope

    source = frame[top:bottom, left:right]
    warped = cv2.remap(
        source,
        map_x.astype(np.float32),
        map_y.astype(np.float32),
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT_101,
    )
    frame[top:bottom, left:right] = warped
    return frame


def _point(center, radius: float, angle_degrees: float) -> tuple[int, int]:
    angle = math.radians(angle_degrees)
    return (
        round(center[0] + math.cos(angle) * radius),
        round(center[1] + math.sin(angle) * radius),
    )


def _draw_segmented_ring(image, center, radius, count, start_angle, color, thickness):
    for index in range(count):
        angle = start_angle + index * 360.0 / count
        gap = 360.0 / count * 0.24
        start = _point(center, radius, angle)
        end = _point(center, radius, angle + 360.0 / count - gap)
        cv2.line(image, start, end, color, thickness, cv2.LINE_AA)


def _draw_tick_marks(
    image, center, radius, count, start_angle, color, thickness
):
    for index in range(count):
        angle = start_angle + index * 360.0 / count
        inner = radius - (8 if index % 5 == 0 else 4)
        cv2.line(
            image,
            _point(center, inner, angle),
            _point(center, radius, angle),
            color,
            thickness,
            cv2.LINE_AA,
        )


def _draw_poly(image, center, radius, sides, rotation, color, thickness):
    points = np.array(
        [
            _point(center, radius, rotation + index * 360.0 / sides)
            for index in range(sides)
        ],
        dtype=np.int32,
    )
    cv2.polylines(image, [points], True, color, thickness, cv2.LINE_AA)


def _draw_gauge(image, center, radius, charge, thickness, palette):
    cv2.ellipse(
        image, center, (radius, radius), 0, -90, 270, palette["dim"], thickness, cv2.LINE_AA
    )
    if charge > 0.01:
        end_angle = -90 + 359.0 * charge
        gauge_color = palette["structure"] if charge < 0.72 else palette["alert"]
        cv2.ellipse(
            image,
            center,
            (radius, radius),
            0,
            -90,
            end_angle,
            gauge_color,
            thickness + 1,
            cv2.LINE_AA,
        )


def _draw_target_brackets(image, center, radius, color, thickness):
    inner = int(radius * 1.17)
    outer = inner + max(9, int(radius * 0.13))
    for angle in (0, 90, 180, 270):
        cv2.line(
            image,
            _point(center, inner, angle),
            _point(center, outer, angle),
            color,
            thickness,
            cv2.LINE_AA,
        )
        for side in (-1, 1):
            cv2.line(
                image,
                _point(center, outer, angle + side * 8),
                _point(center, outer - 5, angle + side * 8),
                color,
                thickness,
                cv2.LINE_AA,
            )


def _draw_conduits(image, hand: PalmData, center, color, thickness):
    for point in hand.fingertips.values():
        cv2.line(image, point, center, color, thickness, cv2.LINE_AA)
        cv2.circle(image, point, max(2, thickness + 1), color, -1, cv2.LINE_AA)


def _draw_shockwaves(image, center, base_radius, effects, thickness, palette):
    for wave in effects.shockwaves:
        progress = min(1.0, wave.age / 0.8)
        radius = int(base_radius * (0.7 + progress * 1.8))
        alpha = 1.0 - progress
        color = _scaled_color(palette["bright"], alpha)
        cv2.circle(image, center, radius, color, thickness, cv2.LINE_AA)
        if radius > 8:
            _draw_poly(
                image, center, radius, 6, 30 + progress * 30, color, thickness
            )


def draw_pull_rectangle(
    frame: np.ndarray,
    effect: PullRectangleEffect,
    palette=PALETTES[0],
) -> np.ndarray:
    """Draw a subtle, theme-colored portal stretched between index fingers."""
    if not effect.visible or effect.endpoints is None:
        return frame

    first, second = effect.endpoints
    dx = second[0] - first[0]
    dy = second[1] - first[1]
    width = math.hypot(dx, dy)
    if width < 2:
        return frame

    opening = min(1.0, effect.age / 0.2)
    height = max(24.0, effect.palm_size * 1.15) * opening
    perpendicular_x = -dy / width * height / 2.0
    perpendicular_y = dx / width * height / 2.0
    corners = np.array(
        [
            [round(first[0] + perpendicular_x), round(first[1] + perpendicular_y)],
            [round(second[0] + perpendicular_x), round(second[1] + perpendicular_y)],
            [round(second[0] - perpendicular_x), round(second[1] - perpendicular_y)],
            [round(first[0] - perpendicular_x), round(first[1] - perpendicular_y)],
        ],
        dtype=np.int32,
    )

    overlay = frame.copy()
    fill_color = tuple(int(channel * 0.55) for channel in palette["core"])
    cv2.fillConvexPoly(overlay, corners, fill_color, cv2.LINE_AA)
    fill_alpha = 0.12 * effect.opacity
    cv2.addWeighted(overlay, fill_alpha, frame, 1.0 - fill_alpha, 0, frame)
    frame_color = _scaled_color(palette["bright"], 0.75 * effect.opacity)
    cv2.polylines(
        frame,
        [corners],
        True,
        frame_color,
        1,
        cv2.LINE_AA,
    )

    corner_length = max(6, min(18, round(min(width, height) * 0.18)))
    for index, corner in enumerate(corners):
        previous = corners[(index - 1) % 4]
        following = corners[(index + 1) % 4]
        previous_vector = previous - corner
        following_vector = following - corner
        previous_length = max(1.0, float(np.linalg.norm(previous_vector)))
        following_length = max(1.0, float(np.linalg.norm(following_vector)))
        previous_end = corner + (previous_vector / previous_length * corner_length).astype(int)
        following_end = corner + (following_vector / following_length * corner_length).astype(int)
        cv2.line(
            frame,
            tuple(corner),
            tuple(previous_end),
            frame_color,
            2,
            cv2.LINE_AA,
        )
        cv2.line(
            frame,
            tuple(corner),
            tuple(following_end),
            frame_color,
            2,
            cv2.LINE_AA,
        )

    center = tuple(np.mean(corners, axis=0).astype(int))
    cv2.circle(
        frame,
        center,
        2,
        _scaled_color(palette["bright"], effect.opacity),
        -1,
        cv2.LINE_AA,
    )
    return frame


def draw_hud(
    frame,
    hand: PalmData,
    effects: HudEffects,
    palette=PALETTES[0],
    reality_bend: float = 0.0,
) -> np.ndarray:
    """Blend a translucent HUD over the camera frame and return the result."""
    overlay = np.zeros_like(frame)
    glow = np.zeros_like(frame)

    base_radius = max(
        MIN_HUD_RADIUS,
        min(MAX_HUD_RADIUS, hand.palm_size * HUD_RADIUS_PALM_SCALE),
    )
    palm_radius = max(12, hand.palm_size * REALITY_BEND_PALM_RADIUS_SCALE)
    transition = max(0.0, min(1.0, reality_bend))
    transition = transition * transition * (3.0 - 2.0 * transition)
    radius = int(
        base_radius * (1.0 - transition) + palm_radius * transition
    )
    radius = int(
        radius
        * (0.83 + effects.assembly_progress * 0.17)
        * (1.0 + effects.charge_level * 0.16)
    )
    center = hand.center
    base_thickness = max(1, min(4, round(hand.palm_size / 42)))
    compact_thickness = max(1, min(2, round(hand.palm_size / 75)))
    thickness = round(
        base_thickness * (1.0 - transition) + compact_thickness * transition
    )

    if effects.state == "CHARGING":
        core_color = tuple(
            int(
                palette["core"][channel] * (1.0 - effects.charge_level)
                + palette["bright"][channel] * effects.charge_level
            )
            for channel in range(3)
        )
        bracket_color = palette["alert"]
    elif effects.state == "DISCHARGE":
        core_color = palette["bright"]
        bracket_color = palette["structure"]
    else:
        core_color = palette["core"]
        bracket_color = palette["structure"]

    if effects.flash > 0:
        core_color = tuple(
            int(
                core_color[index] * (1.0 - effects.flash)
                + palette["bright"][index] * effects.flash
            )
            for index in range(3)
        )

    assembly_scale = effects.assembly_progress
    _draw_segmented_ring(
        overlay,
        center,
        int(radius * assembly_scale),
        12,
        effects.outer_angle,
        palette["structure"],
        thickness,
    )
    _draw_segmented_ring(
        overlay,
        center,
        int(radius * 0.82 * assembly_scale),
        8,
        effects.inner_angle,
        core_color,
        thickness + 1,
    )
    _draw_tick_marks(
        overlay,
        center,
        int(radius * 1.08),
        48,
        effects.outer_angle,
        palette["dim"],
        thickness,
    )
    _draw_gauge(
        overlay,
        center,
        int(radius * 1.18),
        effects.charge_level,
        thickness,
        palette,
    )

    _draw_poly(
        overlay,
        center,
        radius * 0.67,
        6,
        effects.inner_angle,
        palette["structure"],
        thickness,
    )
    _draw_poly(
        overlay,
        center,
        radius * 0.48,
        3,
        -effects.outer_angle,
        core_color,
        thickness + 1,
    )
    cv2.circle(
        overlay,
        center,
        max(4, int(radius * 0.18)),
        core_color,
        thickness + 1,
        cv2.LINE_AA,
    )
    cv2.circle(
        overlay,
        center,
        max(2, int(radius * 0.07)),
        palette["bright"],
        -1,
        cv2.LINE_AA,
    )
    _draw_target_brackets(overlay, center, radius, bracket_color, thickness)

    if effects.state == "CHARGING":
        _draw_conduits(overlay, hand, center, core_color, thickness)

    _draw_shockwaves(overlay, center, radius, effects, thickness, palette)
    _draw_hand_readout(overlay, hand, radius, thickness, effects.charge_level, palette)

    cv2.circle(glow, center, radius, core_color, max(5, thickness * 4), cv2.LINE_AA)
    cv2.circle(glow, center, max(5, radius // 4), core_color, thickness * 5, cv2.LINE_AA)
    cv2.addWeighted(cv2.GaussianBlur(glow, (0, 0), sigmaX=7), 0.28, overlay, 1.0, 0, overlay)
    return cv2.addWeighted(frame, 1.0, overlay, 0.76, 0)


def _draw_hand_readout(
    image, hand: PalmData, radius: int, thickness: int, charge_level: float, palette
) -> None:
    height, width = image.shape[:2]
    x = max(8, min(width - 125, hand.center[0] + radius + 16))
    y = max(20, min(height - 28, hand.center[1] + radius + 22))
    cv2.putText(
        image,
        f"VEC: {hand.roll_angle:+.1f} deg",
        (x, y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.42,
        palette["core"],
        max(1, thickness),
        cv2.LINE_AA,
    )
    cv2.putText(
        image,
        f"PWR: {charge_level * 100:02.0f}%",
        (x, y + 18),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.42,
        palette["structure"],
        max(1, thickness),
        cv2.LINE_AA,
    )


def draw_telemetry(
    frame, state: str, fps: float, palette=PALETTES[0]
) -> np.ndarray:
    """Draw a small fixed-position suit status panel."""
    panel = frame.copy()
    cv2.rectangle(panel, (14, 14), (258, 127), PANEL_BG, -1)
    frame = cv2.addWeighted(panel, 0.62, frame, 0.38, 0)
    accent = palette["alert"] if state == "DISCHARGE" else palette["structure"]
    cv2.line(frame, (14, 14), (92, 14), accent, 2, cv2.LINE_AA)
    cv2.putText(
        frame,
        "MK-85 // NANOTECH HUD",
        (25, 39),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        palette["core"],
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        f"STATE: {state}",
        (25, 65),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        accent,
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        f"COLOR: {palette['name']}",
        (25, 88),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.43,
        palette["structure"],
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        f"FPS: {fps:04.1f}",
        (25, 112),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.43,
        palette["bright"],
        1,
        cv2.LINE_AA,
    )
    return frame


def draw_no_target(frame) -> np.ndarray:
    """Show an unobtrusive reticle and status text when no hand is visible."""
    height, width = frame.shape[:2]
    center = (width // 2, height // 2)
    cv2.circle(frame, center, 22, DIM_CYAN, 1, cv2.LINE_AA)
    cv2.line(frame, (center[0] - 34, center[1]), (center[0] - 14, center[1]), DIM_CYAN, 1)
    cv2.line(frame, (center[0] + 14, center[1]), (center[0] + 34, center[1]), DIM_CYAN, 1)
    cv2.putText(
        frame,
        "NO TARGET",
        (center[0] - 42, center[1] + 48),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.48,
        DIM_CYAN,
        1,
        cv2.LINE_AA,
    )
    return frame


def draw_tutorial(frame, palette=PALETTES[0]) -> np.ndarray:
    """Draw the gesture cheat sheet along the bottom edge of the frame."""
    height, width = frame.shape[:2]
    panel_width = min(680, width - 24)
    panel_height = 126
    left = (width - panel_width) // 2
    top = height - panel_height - 14
    panel = frame.copy()
    cv2.rectangle(
        panel,
        (left, top),
        (left + panel_width, top + panel_height),
        PANEL_BG,
        -1,
    )
    frame = cv2.addWeighted(panel, 0.76, frame, 0.24, 0)
    cv2.line(
        frame,
        (left, top),
        (left + min(110, panel_width), top),
        palette["structure"],
        2,
        cv2.LINE_AA,
    )
    font = cv2.FONT_HERSHEY_SIMPLEX
    cv2.putText(
        frame,
        "FIST -> OPEN: ENERGY BLAST",
        (left + 14, top + 25),
        font,
        0.48,
        palette["bright"],
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "CLAP BOTH HANDS: SWITCH COLOR THEME",
        (left + 14, top + 48),
        font,
        0.40,
        palette["structure"],
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "J: REALITY BEND ON / OFF",
        (left + 14, top + 70),
        font,
        0.40,
        palette["bright"],
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "H: HIDE / SHOW",
        (left + 14, top + 92),
        font,
        0.40,
        palette["core"],
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "INDEX FINGERS TOGETHER -> PULL APART: RECTANGLE",
        (left + 14, top + 114),
        font,
        0.36,
        palette["bright"],
        1,
        cv2.LINE_AA,
    )
    return frame
