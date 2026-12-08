# SPDX-License-Identifier: MIT
"""Double tap to wake, where the touchscreen driver has a switch.

The profile names the driver's boolean module parameter (`double_tap.parameter`,
under /sys/module); the battery helper writes it, the choice lives in STATE
(readable by everyone, written only by the helper), and the battery service
applies it again at every boot.  Off unless the person turns it on: in sleep
the touch controller then stays powered in its low-power mode, which uses
some battery.
"""
import json
import os
from pathlib import Path
import re

from . import device

STATE = Path("/var/lib/galaxy-companion/double-tap.json")
PARAMETER = re.compile(r"/sys/module/[A-Za-z0-9_]+/parameters/[A-Za-z0-9_]+")


def config():
    return device.current().double_tap if device.current().has("double-tap-wake") else {}


def parameter():
    path = config().get("parameter", "")
    return Path(path) if isinstance(path, str) and PARAMETER.fullmatch(path) else None


def available():
    return parameter() is not None


def present():
    path = parameter()
    return path is not None and path.exists()


def read_kernel():
    path = parameter()
    if path is None:
        return None
    try:
        value = path.read_text().strip()
    except OSError:
        return None
    return {"Y": True, "1": True, "N": False, "0": False}.get(value)


def load(path=STATE):
    try:
        value = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    enabled = value.get("enabled") if isinstance(value, dict) else None
    return enabled if isinstance(enabled, bool) else None


def enabled():
    """The saved choice; off when there is none."""
    return bool(load())


def save(enabled, path=STATE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps({"enabled": bool(enabled)}))
    os.chmod(temp, 0o644)
    os.replace(temp, path)


def apply(saved=None):
    """Bring the driver in line with the saved choice; returns what was written."""
    saved = load() if saved is None else saved
    path = parameter()
    if saved is None or path is None or not path.exists():
        return None
    if read_kernel() == saved:
        return None
    path.write_text("Y\n" if saved else "N\n")
    return "double tap to wake " + ("on" if saved else "off")
