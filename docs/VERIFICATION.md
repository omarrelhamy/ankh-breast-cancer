# Setup verification — 6 November 2026

- Source commit: `957a1dabe3fe66cbaf1c7d9562991f74cf92ba69`
- [GitHub Actions run](https://github.com/omarrelhamy/ankh-breast-cancer/actions/runs/42236194433): completed successfully.
- `python -m compileall -q vision`: passed.
- `python -m pytest -q vision/tests`: **4 passed in 2.40s**.
- Environment observed in run logs: Python 3.11.18; torch 2.15.0+cpu; torchvision 0.29.2+cpu; numpy 2.4.6; pandas 3.1.1; opencv-python-headless 5.0.0.93; Pillow 13.0.0; pytest 9.2.0.

These tests exercise synthetic data conversion, crop padding and focal loss. They do not establish real-data annotation quality, patient separation in the actual dataset, detector/classifier performance, checkpoint resume behavior or clinical validity. GPU training dependencies and a full training environment remain to be validated.
