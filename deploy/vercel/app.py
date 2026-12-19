"""Vercel entrypoint for the ANKH dashboard (real CPU inference, nothing stored).

The imaging-v1.0 weights (three models + the outline U-Net) are downloaded from the GitHub release into /tmp on the
first analysis of each cold instance and checked against their SHA-256 hashes. Public
ClinVar demo files and sample cases are bundled in demo-data/ by the build script.
"""
import json
import os
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))

DATA = HERE / "demo-data"
MODELS = Path("/tmp/ankh-models")
CONFIG = Path("/tmp/ankh-imaging.json")
os.environ.setdefault("ANKH_IMAGING_CONFIG", str(CONFIG))
os.environ.setdefault("ANKH_MAX_UPLOAD_BYTES", "4400000")  # Vercel request body limit is 4.5 MB
os.environ.setdefault("ANKH_ALLOWED_HOSTS", "*")
os.environ.setdefault("ANKH_HOSTED", "1")
if (DATA / "clinvar_demo.vcf").exists():
    os.environ.setdefault("ANKH_PUBLIC_DEMO_DIR", str(DATA))
if (DATA / "samples").is_dir():
    os.environ.setdefault("ANKH_SAMPLES_DIR", str(DATA / "samples"))

import torch  # noqa: E402

torch.set_num_threads(max(1, os.cpu_count() or 1))

from dashboard.inference import LocalInference  # noqa: E402
from dashboard.app import create_app  # noqa: E402

_fetch_lock = threading.Lock()


class HostedInference(LocalInference):
    """Same frozen system as the local demo; fetches the verified weights first."""

    def _load(self):
        if self.pipe is None:
            with _fetch_lock:
                if not CONFIG.exists():
                    from vision.download_weights import fetch

                    release = HERE / "configs" / "imaging-release.json"
                    fetch(MODELS, release)
                    config = json.loads(release.read_text())
                    for key in ("mass_detector", "calc_detector", "classifier", "segmenter"):
                        if key in config:
                            config[key]["path"] = str(MODELS / Path(config[key]["path"]).name)
                    CONFIG.write_text(json.dumps(config))
        super()._load()


app = create_app(imaging_runner=HostedInference())
