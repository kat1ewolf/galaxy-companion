# SPDX-License-Identifier: MIT
"""Fast charging on or off, where the device's charger driver has a switch.

Samsung's "Fast charging" setting: with it off, an adapter that could charge
faster is used like an ordinary one.  The profile names the kernel's switch,
a boolean module parameter (`fast_charge.parameter`, under /sys/module), and
the privileged helper writes it.  The choice lives in STATE, readable by
everyone and written only by that helper; the charge-limit service applies it
again at every boot, since a module parameter does not survive a restart.

Without a saved choice nothing is written: the driver's own default stays.
"""
import json
import os
from pathlib import Path
import re

from . import device

STATE = Path("/var/lib/galaxy-companion/fast-charge.json")
# Only a module parameter, never an arbitrary file: the helper runs as root.
PARAMETER = re.compile(r"/sys/module/[A-Za-z0-9_]+/parameters/[A-Za-z0-9_]+")


def config():
    return device.current().fast_charge if device.current().has("fast-charge") else {}


def parameter():
    """The switch's path when the profile names a valid one, else None."""
    path = config().get("parameter", "")
    return Path(path) if isinstance(path, str) and PARAMETER.fullmatch(path) else None


def available():
    return parameter() is not None


def present():
    """The driver is loaded and its switch exists right now."""
    path = parameter()
    return path is not None and path.exists()


def read_kernel():
    """What the driver is doing now: True, False, or None when unknown."""
    path = parameter()
    if path is None:
        return None
    try:
        value = path.read_text().strip()
    except OSError:
        return None
    return {"Y": True, "1": True, "N": False, "0": False}.get(value)


def running():
    """Whether fast charging is happening now, where the driver says so.

    Read from an `active` parameter next to the switch (or the profile's
    `active` path); None when the driver has no such report.
    """
    path = parameter()
    if path is None:
        return None
    active = config().get("active")
    active = Path(active) if isinstance(active, str) and PARAMETER.fullmatch(active) \
        else path.with_name("active")
    try:
        value = active.read_text().strip()
    except OSError:
        return None
    return {"Y": True, "1": True, "N": False, "0": False}.get(value)


def load(path=STATE):
    """The saved choice, or None when the person never changed it."""
    try:
        value = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    enabled = value.get("enabled") if isinstance(value, dict) else None
    return enabled if isinstance(enabled, bool) else None


def enabled():
    """What the switch should show: the saved choice, else what the driver does."""
    saved = load()
    if saved is not None:
        return saved
    current = read_kernel()
    return True if current is None else current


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
    return "fast charging " + ("on" if saved else "off")
