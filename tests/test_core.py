"""Lock Screen helpers. Run: python3 tests/test_core.py"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
tmp = tempfile.mkdtemp()
os.environ["XDG_CONFIG_HOME"] = tmp
os.environ["XDG_CACHE_HOME"] = tmp
sys.path.insert(0, str(ROOT / "usr/lib/hefftor-betterlockscreen-gui"))
from lockgui import core  # noqa: E402


def test_command():
    assert core.build_command("/a b.png", 0.5, 40, "each") == [
        "betterlockscreen", "-u", "/a b.png", "--fx", "dim,blur,dimblur",
        "--blur", "0.5", "--dim", "40"]
    assert core.build_command("/x.png", 1, 0, "span")[-1] == "--span"


def test_old_config_and_limits():
    os.makedirs(core.CONFIG_DIR, exist_ok=True)
    Path(core.CONFIG).write_text("path=/usr/share/backgrounds\n")
    s = core.load()
    assert s["path"] == "/usr/share/backgrounds" and s["blur"] == 1.0
    Path(core.CONFIG).write_text("[settings]\nblur=0\ndim=500\ndisplay=bogus\n")
    s = core.load()
    assert s["blur"] == 0.1 and s["dim"] == 100 and s["display"] == "each"   # never blur 0
    core.save({"path": "/p", "blur": 0.3, "dim": 20, "display": "span", "last": "/p/x.jpg"})
    assert core.load() == {"path": "/p", "blur": 0.3, "dim": 20, "display": "span", "last": "/p/x.jpg"}


def test_images_and_cache():
    d = Path(tmp) / "pics"
    d.mkdir()
    for n in ("b.JPG", "a.png", ".hidden.png", "notes.txt", "c.webp"):
        (d / n).write_text("x")
    assert [os.path.basename(p) for p in core.images(str(d))] == ["a.png", "b.JPG", "c.webp"]
    assert core.cached_lock() is None
    os.makedirs(core.CACHE)
    (Path(core.CACHE) / "lock_dimblur.png").write_text("x")
    assert core.cached_lock().endswith("lock_dimblur.png")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
