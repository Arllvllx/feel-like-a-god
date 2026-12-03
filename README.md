# Hand Tracker

A small Python webcam demo that detects hand landmarks with MediaPipe and draws
them on the live video feed.

## Requirements

- Python 3.12
- A working webcam

## Setup

Create and activate a virtual environment, then install the dependencies:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The MediaPipe Hand Landmarker model is included as `hand_landmarker.task`.

## Run

From the project directory:

```bash
python "hand tracker.py"
```

Press `q` to quit. The first run may require granting camera access to your
terminal or Python application in your operating system's privacy settings.
