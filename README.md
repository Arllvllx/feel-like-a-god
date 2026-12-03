# Mark 85 Nanotech Repulsor & Arc Reactor HUD

A real-time webcam hand tracker with a procedural Iron Man-inspired HUD. The
hand-anchored rings, reactor geometry, glow, telemetry, and repulsor shockwaves
are drawn with OpenCV and NumPy; no image or font assets are used.

## Requirements

- Python 3.12
- A webcam, with camera permission enabled for your terminal or Python on macOS

## Setup

Create and activate a virtual environment, then install the dependencies.
`requirements.txt` pins MediaPipe to `0.10.21` for the classic
`mp.solutions.hands` API:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run

```bash
python main.py
```

The original entry point still works:

```bash
python "hand tracker.py"
```

Show one or two hands in view and press `q` or `Esc` to quit.

## Gesture guide

- **STANDBY:** Keep your hand visible and relaxed or partly open.
- **CHARGING:** Spread your fingers wide. The reactor brightens, the power
  gauge rises, and energy conduits connect your fingertips to the palm.
- **DISCHARGE:** Hold a closed fist briefly, then open it to at least three
  extended fingers. A repulsor shockwave fires; a short cooldown prevents
  repeated blasts. A quick thumb-index pinch and release is also supported.
- **SNAP WAVE:** Quickly touch your thumb to your middle fingertip, then release
  to send out a smaller, subtle shockwave. It has a brief cooldown and does not
  trigger the full repulsor blast.
- **COLOR PALETTES:** Hold up one finger for Crimson, two for Emerald, or
  three for Violet. You can also press `1`, `2`, or `3`. Arc Cyan is the
  default. Hand selection waits for a steady pose; after firing a blast, open
  your hand fully once before selecting another theme. Themes stay selected
  until you choose a different one.
- **NO TARGET:** Move your hand out of view.

The on-screen vector readout shows the palm's orientation in degrees. The
corner panel displays the active state, selected palette, and smoothed frame
rate. A bottom-of-screen tutorial lists the gestures; press `h` to hide or show
it.

## How the math works

- **Smooth motion:** Ring angles advance by angular speed multiplied by elapsed
  time (`dt` from `time.perf_counter()`). Sine and cosine turn each angle into
  screen coordinates, so the rings rotate consistently at different frame
  rates.
- **Holographic glow:** HUD lines are drawn on separate image buffers. A
  blurred copy creates soft bloom, then `cv2.addWeighted()` blends the glow and
  crisp lines over the camera image.
- **Distance-independent gestures:** Finger spread and pinch distances are
  divided by the wrist-to-middle-knuckle palm size. The resulting ratios stay
  roughly consistent as your hand moves closer to or farther from the camera.

## Project layout

- `config.py` — Colors, gesture thresholds, camera, and sizing settings.
- `tracker.py` — MediaPipe `mp.solutions.hands` and normalized palm data.
- `effects.py` — Delta-time gesture state, animation, and shockwaves.
- `hud_renderer.py` — Procedural OpenCV HUD and telemetry drawing.
- `main.py` — Webcam loop, FPS smoothing, and clean shutdown.
