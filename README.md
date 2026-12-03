# Mark 85 Nanotech Repulsor & Arc Reactor HUD

> A Python 3.12 webcam hand-tracking HUD with gesture-controlled effects,
> procedural OpenCV graphics, and local camera processing.

[![CI](https://github.com/Arllvllx/arlls-hand-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/Arllvllx/arlls-hand-tracker/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

The hand-anchored rings, reactor geometry, glow, telemetry, and repulsor
shockwaves are drawn with OpenCV and NumPy; no image or font assets are used.

## Requirements

- Python 3.12
- A webcam, with camera permission enabled for your terminal or Python on macOS

## Quick start (macOS/Linux)

With Python 3.12 installed, create an environment, install dependencies, and
launch the app with one command:

```bash
python3.12 -m venv .venv && \
  .venv/bin/python -m pip install -r requirements.txt && \
  .venv/bin/python main.py
```

On Windows, run these from PowerShell:

```bash
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

The original entry point still works:

```bash
python "hand tracker.py"
```

Show one or two hands in view and press `q` or `Esc` to quit. On macOS, grant
camera access to the terminal or Python process if prompted.

The app processes webcam frames locally and does not upload them. This is a
desktop webcam project; it does not currently have a browser-hosted live demo.

## Gesture guide

- **STANDBY:** Keep your hand visible and relaxed or partly open.
- **CHARGING:** Spread your fingers wide. The reactor brightens, the power
  gauge rises, and energy conduits connect your fingertips to the palm.
- **DISCHARGE:** Hold a closed fist briefly, then open it to at least three
  extended fingers. A repulsor shockwave fires; a short cooldown prevents
  repeated blasts.
- **COLOR PALETTES:** Bring both hands together in a quick clap to cycle
  through Arc Cyan, Crimson, Emerald, and Violet. The clap is detected from the
  hands' approach speed and palm-relative distance, with a cooldown to prevent
  accidental repeated changes. No sound module or microphone access is needed.
- **REALITY BEND:** Press `j` to toggle a high-tech phase field around the
  tracked palm, with gentle refraction, rotating scan arcs, perimeter ticks,
  and corner brackets. HUD rings smoothly contract to fit within the palm as
  the effect fades in, then expand smoothly when it fades out.
- **FIREWORKS:** While Reality Bend is active, raise only your middle finger
  to launch small, colorful fireworks from its fingertip. Lower it to stop.
- **PORTAL:** Show both hands and make a peace sign with at least one hand.
  With Reality Bend enabled (`j`), a glowing, refractive portal appears between
  your hands; move them apart to grow it and closer together to shrink it.
  Relax the peace sign or disable Reality Bend to dismiss it.
- **NO TARGET:** Move your hand out of view.

The on-screen vector readout shows the palm's orientation in degrees. The
corner panel displays the active state, selected palette, and smoothed frame
rate. A bottom-of-screen tutorial lists the gestures and controls; press `h` to
hide or show it.

## Development

MediaPipe is pinned to `0.10.21` for its classic `mp.solutions.hands` API.
Automated gesture/rendering tests use synthetic hand data and do not require a
webcam:

```bash
python -m unittest discover -s tests -v
python -m py_compile config.py tracker.py effects.py hud_renderer.py main.py "hand tracker.py"
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines and
[CHANGELOG.md](CHANGELOG.md) for release notes.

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
