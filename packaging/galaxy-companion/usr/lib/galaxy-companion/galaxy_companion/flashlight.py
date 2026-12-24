# SPDX-License-Identifier: MIT
"""The device's torch, for the Flashlight page: works on any desktop.

The LED is read from sysfs and switched by writing its brightness, which
70-galaxy-companion-flashlight.rules lets the video group do; without that
permission galaxy-companion-flashlight is tried.  Levels are on a 0-255 scale
whatever the LED's own maximum.  A quick settings tile, if the desktop has
one, watches the settings below and reads the LED back when told it changed.
"""
import os
import re
import subprocess
from pathlib import Path

from gi.repository import Gio

from . import device

LEDS = Path(os.environ.get("GALAXY_COMPANION_LEDS", "/sys/class/leds"))
HELPER = "/usr/libexec/galaxy-companion-flashlight"
SCHEMA = "io.github.agcarbajo.GalaxyCompanion.Flashlight"
DEFAULT_LEVEL = 128


def _config():
    profile = device.current()
    return profile.flashlight if profile.has("flashlight") else {}


def led():
    name = _config().get("led", "white:flash")
    if not re.fullmatch(r"[A-Za-z0-9_:.-]+", name or ""):
        return None
    path = LEDS / name
    return path if path.is_dir() else None


def available():
    return led() is not None


def _read(name):
    try:
        return int((led() / name).read_text().strip())
    except (OSError, ValueError, TypeError):
        return 0


def maximum():
    return max(1, _read("max_brightness"))


def level():
    """The current level on the 0-255 scale; 0 is off."""
    raw = _read("brightness")
    return 0 if raw <= 0 else max(1, round(raw * 255 / maximum()))


def set_level(value):
    """Lights the torch at a 0-255 level, or switches it off with 0."""
    value = max(0, min(255, int(value)))
    raw = 0 if value == 0 else max(1, round(value * maximum() / 255))
    try:
        (led() / "brightness").write_text(f"{raw}\n")
    except PermissionError:
        argv = [HELPER, "on", str(max(1, value))] if value else [HELPER, "off"]
        subprocess.run(argv, check=False, capture_output=True, timeout=10)
    _announce(value)


_SETTINGS = None


def _settings():
    """Galaxy Companion's torch settings and the profile's own, when installed.

    Made once: the API reads the stored level on every refresh (each second),
    and every new GSettings object subscribed to dconf's change signals and
    unsubscribed again when dropped (six match-rule calls a second on the
    system bus)."""
    global _SETTINGS
    if _SETTINGS is None:
        source = Gio.SettingsSchemaSource.get_default()
        _SETTINGS = [
            Gio.Settings.new(schema)
            for schema in dict.fromkeys((SCHEMA, _config().get("schema", "")))
            if schema and source is not None and source.lookup(schema, True) is not None
        ]
    return _SETTINGS


def stored_level():
    for settings in _settings():
        if "brightness" in settings.props.settings_schema.list_keys():
            return max(1, min(255, settings.get_int("brightness")))
    return DEFAULT_LEVEL


def _announce(value):
    for settings in _settings():
        keys = settings.props.settings_schema.list_keys()
        if value and "brightness" in keys:
            settings.set_int("brightness", value)
        if "on" in keys:
            settings.set_boolean("on", bool(value))
