"""Run the webcam-based Mark 85 repulsor and arc-reactor HUD."""

import math
import time

import cv2

from config import (
    CAMERA_HEIGHT,
    CAMERA_INDEX,
    CAMERA_WIDTH,
    PALETTES,
    REALITY_BEND_TRANSITION_SPEED,
    WINDOW_NAME,
)
from effects import ClapPaletteSelector, HudEffects, PullRectangleEffect
from hud_renderer import (
    apply_reality_bend,
    draw_hud,
    draw_no_target,
    draw_pull_rectangle,
    draw_reality_bend_overlay,
    draw_telemetry,
    draw_tutorial,
)
from tracker import HandTracker


def main() -> None:
    tracker = HandTracker()
    camera = cv2.VideoCapture(CAMERA_INDEX)
    if not camera.isOpened():
        camera.release()
        tracker.close()
        raise RuntimeError(
            "Could not open the webcam. Check camera connection and macOS privacy permissions."
        )
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)

    effects_by_hand: dict[str, HudEffects] = {}
    palette_selector = ClapPaletteSelector()
    pull_rectangle = PullRectangleEffect()
    tutorial_visible = True
    reality_bend_enabled = False
    reality_bend_progress = 0.0
    previous_time = time.perf_counter()
    smoothed_fps = 0.0

    try:
        while True:
            success, frame = camera.read()
            if not success:
                print("Webcam frame could not be read; stopping.")
                break

            frame = cv2.flip(frame, 1)
            now = time.perf_counter()
            dt = min(now - previous_time, 0.1)
            previous_time = now
            instant_fps = 1.0 / max(dt, 1e-6)
            smoothed_fps = instant_fps if smoothed_fps == 0 else (
                smoothed_fps * 0.9 + instant_fps * 0.1
            )
            target_bend = 1.0 if reality_bend_enabled else 0.0
            bend_blend = 1.0 - math.exp(-REALITY_BEND_TRANSITION_SPEED * dt)
            reality_bend_progress += (
                target_bend - reality_bend_progress
            ) * bend_blend

            hands = tracker.process(frame)
            current_ids = set()
            for hand in hands:
                hand_id = hand.handedness
                current_ids.add(hand_id)
                effects = effects_by_hand.setdefault(hand_id, HudEffects())
                effects.update(hand, dt, reality_bend_enabled)

            for hand_id in set(effects_by_hand) - current_ids:
                del effects_by_hand[hand_id]

            palette_selector.update(hands, dt)
            pull_rectangle.update(hands, dt, reality_bend_enabled)
            palette = PALETTES[palette_selector.selected]
            if reality_bend_progress > 0.001 and hands:
                primary_hand = max(hands, key=lambda hand: hand.palm_size)
                frame = apply_reality_bend(
                    frame,
                    primary_hand.center,
                    primary_hand.palm_size,
                    now,
                    reality_bend_progress,
                )
                frame = draw_reality_bend_overlay(
                    frame,
                    primary_hand.center,
                    primary_hand.palm_size,
                    now,
                    reality_bend_progress,
                    PALETTES[palette_selector.selected],
                )

            dominant_state = "NO TARGET"
            for hand in hands:
                effects = effects_by_hand[hand.handedness]
                frame = draw_hud(
                    frame, hand, effects, palette, reality_bend_progress
                )
                if (
                    dominant_state == "NO TARGET"
                    or effects.state == "DISCHARGE"
                    or (effects.state == "CHARGING" and dominant_state == "STANDBY")
                ):
                    dominant_state = effects.state

            frame = draw_pull_rectangle(
                frame, pull_rectangle, palette, reality_bend_progress
            )
            if not hands:
                frame = draw_no_target(frame)
            frame = draw_telemetry(frame, dominant_state, smoothed_fps, palette)
            if tutorial_visible:
                frame = draw_tutorial(frame, palette)
            cv2.imshow(WINDOW_NAME, frame)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("h"):
                tutorial_visible = not tutorial_visible
            elif key == ord("j"):
                reality_bend_enabled = not reality_bend_enabled
    finally:
        tracker.close()
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
