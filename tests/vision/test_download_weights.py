import hashlib
import json

import pytest
from vision import download_weights as dw


def make_release(tmp_path, corrupt=None):
    src = tmp_path / "release"
    src.mkdir()
    cfg = {}
    for i, model in enumerate(dw.MODELS):
        name = f"{model}.pt"
        data = f"weights {i}".encode()
        (src / name).write_bytes(b"bad" if model == corrupt else data)
        cfg[model] = {"path": f"local/models/{name}", "sha256": hashlib.sha256(data).hexdigest()}
    config = tmp_path / "release.json"
    config.write_text(json.dumps(cfg))
    return src.as_uri(), config


def test_downloads_and_verifies(tmp_path):
    url, config = make_release(tmp_path)
    out = dw.fetch(tmp_path / "models", config, url)
    assert sorted(p.name for p in out.iterdir()) == sorted(f"{m}.pt" for m in dw.MODELS)
    # Second call finds every file present and verified.
    dw.fetch(out, config, url)


def test_hash_mismatch_removes_file(tmp_path):
    url, config = make_release(tmp_path, corrupt="classifier")
    with pytest.raises(SystemExit, match="hash mismatch for classifier.pt"):
        dw.fetch(tmp_path / "models", config, url)
    assert not (tmp_path / "models" / "classifier.pt").exists()


def test_release_config_lists_the_release_files():
    names = [n for n, _ in dw.release_files(dw.ROOT / "configs" / "imaging-release.json")]
    assert names == ["yolov8s_mass_1536.pt", "yolov8s_calc_tiles_1024.pt", "b4_3class.pt", "unet_outline_256.pt"]
