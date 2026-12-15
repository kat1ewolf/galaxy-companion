# SPDX-License-Identifier: MIT
"""What only GNOME has: Shell extensions, for the GNOME page.

Everything else in Galaxy Companion works on any desktop; this module is the
one place that knows GNOME's settings and where its extensions live.
"""
import os

from gi.repository import Gio, GLib

EXTENSION_DIRS = (
    "/usr/share/gnome-shell/extensions",
    os.path.join(GLib.get_user_data_dir(), "gnome-shell", "extensions"),
)


def available():
    """GNOME Shell is installed (it need not be the desktop running now)."""
    return GLib.find_program_in_path("gnome-shell") is not None


def _shell():
    source = Gio.SettingsSchemaSource.get_default()
    if source is None or source.lookup("org.gnome.shell", True) is None:
        return None
    return Gio.Settings.new("org.gnome.shell")


def installed(uuid):
    return any(os.path.isfile(os.path.join(base, uuid, "metadata.json")) for base in EXTENSION_DIRS)


def enabled(uuid):
    shell = _shell()
    return bool(shell and uuid in shell.get_strv("enabled-extensions")
                and uuid not in shell.get_strv("disabled-extensions")
                and not shell.get_boolean("disable-user-extensions"))


def set_enabled(uuid, on):
    """GNOME keeps the enabled extensions in a list; editing it is the switch."""
    shell = _shell()
    if shell is None:
        return
    current = [item for item in shell.get_strv("enabled-extensions") if item != uuid]
    if on:
        current.append(uuid)
        shell.set_strv("disabled-extensions",
                       [item for item in shell.get_strv("disabled-extensions") if item != uuid])
        shell.set_boolean("disable-user-extensions", False)
    shell.set_strv("enabled-extensions", current)


# System extensions that start out on.  A schema override makes them the
# default for new users; someone who has ever changed the list keeps theirs,
# so each is also turned on once here, and never again: turning it off stays.
DEFAULT_ON = ("touchup@mityax",)


def enable_defaults_once(settings, key="extensions-enabled-once"):
    done = list(settings.get_strv(key))
    changed = False
    for uuid in DEFAULT_ON:
        if uuid not in done and installed(uuid):
            set_enabled(uuid, True)
            done.append(uuid)
            changed = True
    if changed:
        settings.set_strv(key, done)
