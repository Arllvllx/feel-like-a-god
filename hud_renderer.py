"""Procedural OpenCV rendering for the Mark 85 repulsor HUD."""

import math

import cv2
import numpy as np

from config import (
    DIM_CYAN,
    FIREWORK_DURATION,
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
    WHITE,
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


def draw_reality_bend_overlay(
    frame: np.ndarray,
    center: tuple[int, int],
    palm_size: float,
    elapsed: float,
    strength: float,
    palette=PALETTES[0],
) -> np.ndarray:
    """Draw a restrained phase-field reticle around the refracted palm."""
    strength = max(0.0, min(1.0, strength))
    if strength <= 0.01:
        return frame

    radius = max(42, min(150, round(palm_size * 1.15)))
    phase = elapsed * 42.0
    structure = _scaled_color(palette["structure"], 0.72 * strength)
    bright = _scaled_color(palette["bright"], 0.82 * strength)
    dim = _scaled_color(palette["dim"], 0.8 * strength)

    for index in range(3):
        start = (phase + index * 120.0) % 360.0
        cv2.ellipse(
            frame,
            center,
            (radius, radius),
            0,
            start,
            start + 54.0,
            structure if index % 2 else bright,
            1,
            cv2.LINE_AA,
        )

    outer_radius = round(radius * 1.32)
    for index in range(32):
        angle = phase * 0.55 + index * 360.0 / 32
        long_tick = index % 4 == 0
        inner = outer_radius - (9 if long_tick else 4)
        color = bright if long_tick else dim
        cv2.line(
            frame,
            _point(center, inner, angle),
            _point(center, outer_radius, angle),
            color,
            1,
            cv2.LINE_AA,
        )

    sweep_angle = phase * 1.8
    sweep_end = _point(center, radius * 1.28, sweep_angle)
    cv2.line(frame, center, sweep_end, structure, 1, cv2.LINE_AA)
    cv2.circle(frame, sweep_end, 3, bright, 1, cv2.LINE_AA)

    bracket_radius = round(radius * 1.08)
    bracket_length = max(8, round(radius * 0.16))
    for angle in range(0, 360, 90):
        corner = _point(center, bracket_radius, angle)
        tangent = math.radians(angle + 90)
        radial = math.radians(angle)
        along = (
            round(math.cos(tangent) * bracket_length),
            round(math.sin(tangent) * bracket_length),
        )
        inward = (
            round(-math.cos(radial) * bracket_length * 0.7),
            round(-math.sin(radial) * bracket_length * 0.7),
        )
        elbow = (corner[0] + along[0], corner[1] + along[1])
        end = (elbow[0] + inward[0], elbow[1] + inward[1])
        cv2.line(frame, corner, elbow, bright, 2, cv2.LINE_AA)
        cv2.line(frame, elbow, end, bright, 2, cv2.LINE_AA)

    label = "PHASE FIELD // ACTIVE"
    label_origin = (
        max(4, center[0] - radius),
        max(18, center[1] - outer_radius - 9),
    )
    cv2.putText(
        frame,
        label,
        label_origin,
        cv2.FONT_HERSHEY_SIMPLEX,
        0.34,
        structure,
        1,
        cv2.LINE_AA,
    )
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


def _draw_fireworks(image, effects: HudEffects, palette) -> None:
    colors = (palette["bright"], palette["core"], palette["structure"], WHITE)
    for burst in effects.fireworks:
        progress = min(1.0, burst.age / FIREWORK_DURATION)
        fade = (1.0 - progress) ** 1.35
        expansion = 28.0 + 122.0 * (1.0 - (1.0 - progress) ** 2)
        center = burst.center
        shell_color = _scaled_color(palette["bright"], fade * 0.75)
        cv2.circle(
            image,
            center,
            max(1, round(expansion)),
            shell_color,
            1,
            cv2.LINE_AA,
        )

        for index in range(32):
            angle = (
                index * (2.0 * math.pi / 32.0)
                + burst.seed * 0.37
                + math.sin(index * 2.17 + burst.seed) * 0.045
            )
            speed = 82.0 + 58.0 * (0.5 + 0.5 * math.sin(index * 1.71 + burst.seed))
            travel = speed * burst.age
            gravity = 35.0 * burst.age * burst.age
            x = center[0] + math.cos(angle) * travel
            y = center[1] + math.sin(angle) * travel + gravity
            trail_age = max(0.0, burst.age - 0.075)
            trail_travel = speed * trail_age
            trail_gravity = 35.0 * trail_age * trail_age
            tail = (
                round(center[0] + math.cos(angle) * trail_travel),
                round(center[1] + math.sin(angle) * trail_travel + trail_gravity),
            )
            point = (round(x), round(y))
            color = _scaled_color(colors[index % len(colors)], fade)
            cv2.line(image, tail, point, color, 2, cv2.LINE_AA)
            cv2.circle(image, point, 2 if index % 3 else 4, color, -1, cv2.LINE_AA)

        if burst.age < 0.12:
            flash = _scaled_color(palette["bright"], (1.0 - burst.age / 0.12))
            cv2.circle(image, center, max(2, round(7 * (1.0 - burst.age))), flash, -1, cv2.LINE_AA)


def draw_pull_rectangle(
    frame: np.ndarray,
    effect: PullRectangleEffect,
    palette=PALETTES[0],
    reality_bend: float = 0.0,
) -> np.ndarray:
    """Render a glowing, animated refraction window between the user's hands."""
    strength = max(0.0, min(1.0, reality_bend)) * effect.opacity
    if strength <= 0.01 or not effect.visible or effect.endpoints is None:
        return frame

    first, second = effect.endpoints
    dx = second[0] - first[0]
    dy = second[1] - first[1]
    width = math.hypot(dx, dy)
    if width < 2:
        return frame

    height = max(24.0, effect.palm_size * 1.15)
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

    frame_height, frame_width = frame.shape[:2]
    left = max(0, int(np.floor(corners[:, 0].min())))
    right = min(frame_width, int(np.ceil(corners[:, 0].max())) + 1)
    top = max(0, int(np.floor(corners[:, 1].min())))
    bottom = min(frame_height, int(np.ceil(corners[:, 1].max())) + 1)
    if right <= left or bottom <= top:
        return frame

    roi = frame[top:bottom, left:right]
    local_corners = corners - np.array((left, top), dtype=np.int32)
    portal_width = max(2, round(width))
    portal_height = max(2, round(height))
    local_rect = np.array(
        [
            [0, 0],
            [portal_width - 1, 0],
            [portal_width - 1, portal_height - 1],
            [0, portal_height - 1],
        ],
        dtype=np.float32,
    )
    image_to_portal = cv2.getPerspectiveTransform(
        corners.astype(np.float32), local_rect
    )
    portal_to_image = cv2.getPerspectiveTransform(
        local_rect, corners.astype(np.float32)
    )

    yy, xx = np.mgrid[top:bottom, left:right].astype(np.float32)
    denominator = (
        image_to_portal[2, 0] * xx
        + image_to_portal[2, 1] * yy
        + image_to_portal[2, 2]
    )
    safe_denominator = np.where(np.abs(denominator) < 1e-5, 1e-5, denominator)
    u = (
        image_to_portal[0, 0] * xx
        + image_to_portal[0, 1] * yy
        + image_to_portal[0, 2]
    ) / safe_denominator
    v = (
        image_to_portal[1, 0] * xx
        + image_to_portal[1, 1] * yy
        + image_to_portal[1, 2]
    ) / safe_denominator

    phase = effect.elapsed
    ripple_x = np.sin(v * 0.065 - phase * 3.2 + np.sin(u * 0.022)) * min(12.0, height * 0.09)
    ripple_y = np.sin(u * 0.055 + phase * 2.4) * min(8.0, height * 0.06)
    warped_u = u + ripple_x
    warped_v = v + ripple_y
    map_denominator = (
        portal_to_image[2, 0] * warped_u
        + portal_to_image[2, 1] * warped_v
        + portal_to_image[2, 2]
    )
    map_denominator = np.where(
        np.abs(map_denominator) < 1e-5, 1e-5, map_denominator
    )
    map_x = (
        portal_to_image[0, 0] * warped_u
        + portal_to_image[0, 1] * warped_v
        + portal_to_image[0, 2]
    ) / map_denominator
    map_y = (
        portal_to_image[1, 0] * warped_u
        + portal_to_image[1, 1] * warped_v
        + portal_to_image[1, 2]
    ) / map_denominator
    refracted = cv2.remap(
        frame,
        map_x.astype(np.float32),
        map_y.astype(np.float32),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT_101,
    )

    mask = np.zeros(roi.shape[:2], dtype=np.uint8)
    cv2.fillConvexPoly(mask, local_corners, 255, cv2.LINE_AA)
    refracted_mix = cv2.addWeighted(
        roi, 1.0 - 0.78 * strength, refracted, 0.78 * strength, 0
    )
    roi[mask > 0] = refracted_mix[mask > 0]

    texture = np.zeros_like(roi)
    cv2.fillConvexPoly(
        texture,
        local_corners,
        _scaled_color(palette["core"], 0.28),
        cv2.LINE_AA,
    )
    cv2.polylines(
        texture,
        [local_corners],
        True,
        _scaled_color(palette["bright"], 0.32),
        max(4, round(min(width, height) * 0.035)),
        cv2.LINE_AA,
    )

    for row in np.linspace(0.12, 0.88, 7):
        x_values = np.linspace(0, portal_width - 1, 90, dtype=np.float32)
        y_values = (
            row * (portal_height - 1)
            + np.sin(x_values * 0.035 + phase * 2.2 + row * 8.0)
            * min(7.0, height * 0.08)
        )
        curve = np.column_stack((x_values, y_values)).astype(np.float32)
        projected = cv2.perspectiveTransform(
            curve.reshape(1, -1, 2), portal_to_image
        )[0]
        projected -= np.array((left, top), dtype=np.float32)
        cv2.polylines(
            texture,
            [np.round(projected).astype(np.int32)],
            False,
            _scaled_color(palette["structure"], 0.48),
            1,
            cv2.LINE_AA,
        )

    scan_y = (
        0.5 + 0.36 * math.sin(phase * 2.0)
    ) * (portal_height - 1)
    scanline = np.array(
        [[0, scan_y], [portal_width - 1, scan_y]], dtype=np.float32
    ).reshape(1, -1, 2)
    scanline = cv2.perspectiveTransform(scanline, portal_to_image)[0]
    scanline -= np.array((left, top), dtype=np.float32)
    cv2.polylines(
        texture,
        [np.round(scanline).astype(np.int32)],
        False,
        palette["bright"],
        2,
        cv2.LINE_AA,
    )

    glow = cv2.GaussianBlur(texture, (0, 0), sigmaX=5)
    textured = cv2.addWeighted(texture, 1.0, glow, 0.8, 0)
    textured[mask == 0] = 0
    roi[:] = cv2.addWeighted(roi, 1.0, textured, 0.38 * strength, 0)

    border = local_corners.reshape(-1, 1, 2)
    cv2.polylines(
        roi,
        [border],
        True,
        _scaled_color(palette["structure"], strength),
        2,
        cv2.LINE_AA,
    )
    cv2.polylines(
        roi,
        [border],
        True,
        _scaled_color(palette["bright"], strength),
        1,
        cv2.LINE_AA,
    )
    pulse_radius = max(3, round(min(width, height) * (0.035 + 0.012 * math.sin(phase * 3))))
    for corner in local_corners:
        cv2.circle(
            roi,
            tuple(corner),
            pulse_radius,
            _scaled_color(palette["bright"], strength),
            1,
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
    _draw_fireworks(overlay, effects, palette)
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
    panel_height = 150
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
        "J + PEACE SIGN: PORTAL; MOVE HANDS TO RESIZE",
        (left + 14, top + 114),
        font,
        0.36,
        palette["bright"],
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        "J + MIDDLE FINGER: FIREWORKS",
        (left + 14, top + 136),
        font,
        0.36,
        palette["bright"],
        1,
        cv2.LINE_AA,
    )
    return frame
