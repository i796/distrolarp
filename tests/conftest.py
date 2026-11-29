import os
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from distrolarp import core as ds  # noqa: E402

HAS_FASTFETCH = shutil.which("fastfetch") is not None
needs_fastfetch = pytest.mark.skipif(not HAS_FASTFETCH, reason="fastfetch not installed")


def _detects_gpu():
    """CI runners usually have no GPU; fastfetch then can't print a (fake) GPU line at all."""
    if not HAS_FASTFETCH:
        return False
    import json
    import subprocess
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".jsonc", delete=False) as f:
        json.dump({"logo": {"type": "none"}, "modules": [{"type": "gpu", "key": "G", "format": "probe-ok"}]}, f)
    try:
        out = subprocess.run(["fastfetch", "-c", f.name, "--pipe", "true"], capture_output=True, text=True,
                             timeout=30).stdout
    finally:
        os.unlink(f.name)
    return "probe-ok" in out


HAS_GPU = _detects_gpu()


@pytest.fixture
def ff(tmp_path, monkeypatch):
    """Isolated XDG layout; returns a helper that loads a fixture as the user's config."""
    cfg_dir = tmp_path / "config" / "fastfetch"
    cfg_dir.mkdir(parents=True)
    state_dir = tmp_path / "config" / "distrolarp"
    monkeypatch.setattr(ds, "FF_CONFIG", cfg_dir / "config.jsonc")
    monkeypatch.setattr(ds, "STATE_DIR", state_dir)
    monkeypatch.setattr(ds, "STATE_FILE", state_dir / "state.json")
    if hasattr(ds, "LOGO_DIR"):
        monkeypatch.setattr(ds, "LOGO_DIR", cfg_dir / "logo")

    class Env:
        config = cfg_dir / "config.jsonc"

        def load(self, name):
            text = (FIXTURES / name).read_text()
            self.config.write_text(text)
            return text

        def apply(self, logo="Gentoo", name="Gentoo Linux", glyph="", host="", kernel="",
                  cpu="", gpus=(), ram=""):
            """What the app's Apply button does for the fastfetch part."""
            text = self.config.read_text()
            if hasattr(ds, "prepare_config"):
                text = ds.prepare_config(text)
            ds.save_original(text)
            self.config.write_text(ds.ff_apply(text, logo, name, glyph, host, kernel, cpu, list(gpus), ram))
            return self.config.read_text()

        def restore(self):
            out = ds.ff_restore(self.config.read_text())
            self.config.write_text(out)
            ds.STATE_FILE.unlink(missing_ok=True)
            return out

    return Env()
