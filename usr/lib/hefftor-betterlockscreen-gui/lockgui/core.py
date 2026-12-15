# =================================================================
# =                  Author: Brad Heffernan                       =
# =================================================================
"""Everything Lock Screen does that isn't drawing windows.

betterlockscreen divides by the blur level, so it must stay above 0.
"""

import configparser
import os
import re

from gi.repository import GLib

CONFIG_DIR = os.path.join(GLib.get_user_config_dir(), "hefftor-betterlockscreen-gui")
CONFIG = os.path.join(CONFIG_DIR, "settings.conf")
CACHE = os.path.join(GLib.get_user_cache_dir(), "betterlockscreen", "current")
DEFAULT_DIRS = ["/usr/share/backgrounds/hefftorlinux", "/usr/share/backgrounds"]
IMAGE_EXT = (".png", ".jpg", ".jpeg", ".webp")

# HefftorLinux locks with "betterlockscreen -l dimblur" (sxhkd, polybar,
# hefflogout), so dimblur must be cached; dim and blur are kept for
# "-l dim" and "-l blur".
EFFECTS = "dim,blur,dimblur"
EFFECT_LABELS = [("dimblur", "Dimmed and blurred"), ("blur", "Blurred"), ("dim", "Dimmed")]
DISPLAY_MODES = [("each", "Each display"), ("span", "Span all displays")]
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")


def load():
    """Saved choices, with defaults."""
    p = configparser.RawConfigParser(interpolation=None)
    s = {"path": "", "blur": 1.0, "dim": 40, "display": "each", "last": ""}
    try:
        with open(CONFIG, encoding="utf-8") as f:
            text = f.read()
        if not text.lstrip().startswith("["):      # 1.x wrote a bare "path=" line
            text = "[settings]\n" + text
        p.read_string(text)
    except (OSError, configparser.Error, UnicodeDecodeError):
        return s
    sec = p["settings"] if p.has_section("settings") else {}
    s["path"] = sec.get("path", "").strip()
    s["last"] = sec.get("last", "").strip()
    try:
        s["blur"] = min(1.0, max(0.1, float(sec.get("blur", s["blur"]))))
        s["dim"] = min(100, max(0, int(sec.get("dim", s["dim"]))))
    except ValueError:
        pass
    if sec.get("display") in dict(DISPLAY_MODES):
        s["display"] = sec.get("display")
    return s


def save(s):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    p = configparser.RawConfigParser(interpolation=None)
    p["settings"] = {k: str(v) for k, v in s.items()}
    tmp = CONFIG + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        p.write(f)
    os.replace(tmp, CONFIG)


def start_folder(saved):
    for d in [saved] + DEFAULT_DIRS + [GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES) or ""]:
        if d and os.path.isdir(d):
            return d
    return os.path.expanduser("~")


def images(folder):
    """Picture files directly inside folder, sorted by name."""
    try:
        names = os.listdir(folder)
    except OSError:
        return []
    out = [os.path.join(folder, n) for n in names
           if n.lower().endswith(IMAGE_EXT) and not n.startswith(".")]
    return sorted((p for p in out if os.path.isfile(p)), key=lambda p: os.path.basename(p).lower())


def build_command(image, blur, dim, display):
    """betterlockscreen 4.x command that caches the lock images."""
    cmd = ["betterlockscreen", "-u", image, "--fx", EFFECTS,
           "--blur", "%.1f" % blur, "--dim", str(int(dim))]
    if display == "span":
        cmd.append("--span")
    return cmd


def clean(line):
    return ANSI.sub("", line).strip()


def cached_lock(effect="dimblur"):
    """The cached lock picture for an effect, if betterlockscreen made one."""
    for name in ("lock_%s.png" % effect, "wall_%s.png" % effect):
        path = os.path.join(CACHE, name)
        if os.path.isfile(path):
            return path
    return None
