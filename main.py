"""Run the webcam-based Mark 85 repulsor and arc-reactor HUD."""

import time

import cv2

from config import CAMERA_HEIGHT, CAMERA_INDEX, CAMERA_WIDTH, PALETTES, WINDOW_NAME
from effects import HudEffects, PaletteSelector
from hud_renderer import draw_hud, draw_no_target, draw_telemetry, draw_tutorial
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
    palette_selector = PaletteSelector()
    selected_palette = 0
    tutorial_visible = True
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

            hands = tracker.process(frame)
            current_ids = set()
            for hand in hands:
                hand_id = hand.handedness
                current_ids.add(hand_id)
                effects = effects_by_hand.setdefault(hand_id, HudEffects())
                effects.update(hand, dt)

            for hand_id in set(effects_by_hand) - current_ids:
                del effects_by_hand[hand_id]

            if hands:
                primary_hand = max(hands, key=lambda hand: hand.palm_size)
                blast_in_progress = any(
                    effects.cooldown_remaining > 0 or effects.fist_started is not None
                    for effects in effects_by_hand.values()
                )
                selected_palette = palette_selector.update(
                    primary_hand.finger_count,
                    dt,
                    blocked=blast_in_progress,
                )
            else:
                palette_selector.update(0, dt)
            palette = PALETTES[selected_palette]

            dominant_state = "NO TARGET"
            for hand in hands:
                effects = effects_by_hand[hand.handedness]
                frame = draw_hud(frame, hand, effects, palette)
                if (
                    dominant_state == "NO TARGET"
                    or effects.state == "DISCHARGE"
                    or (effects.state == "CHARGING" and dominant_state == "STANDBY")
                ):
                    dominant_state = effects.state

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
            elif key in (ord("1"), ord("2"), ord("3")):
                selected_palette = key - ord("0")
    finally:
        tracker.close()
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
