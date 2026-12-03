# Contributing

Thanks for your interest in improving the hand-tracking HUD.

## Set up the project

Use Python 3.12 and follow the setup steps in [README.md](README.md). Camera
access is only needed when running the interactive app; automated tests use
synthetic hand data and do not require a webcam.

## Before opening a pull request

Run the automated checks:

```bash
python -m unittest discover -s tests -v
python -m py_compile config.py tracker.py effects.py hud_renderer.py main.py "hand tracker.py"
```

Keep changes focused, describe user-visible behavior, and include or update
tests for gesture/state changes. Do not commit credentials, private camera
footage, virtual environments, or generated caches.

## Reporting issues

Use the bug report template and include your operating system, Python version,
camera setup, steps to reproduce, and any relevant error output. Please do not
attach identifiable webcam footage; a description or synthetic example is
preferred.

## Pull requests

Explain the problem being solved, summarize the implementation, and note the
checks you ran. Be respectful and constructive in discussions.
