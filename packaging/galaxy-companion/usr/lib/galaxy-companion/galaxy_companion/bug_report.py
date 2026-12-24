# SPDX-License-Identifier: MIT
"""Bug reports: what galaxy-companion-bug-report can collect.

The helper (root, through polkit) collects, redacts and zips; the developer
page only chooses the areas and shows its progress.  Package versions, the
kernel and failed units are always in the zip.
"""
from pathlib import Path

HELPER = Path("/usr/libexec/galaxy-companion-bug-report")

# area id -> title, in the order the dialog lists them
AREAS = {
    "wifi": "Wi-Fi",
    "bluetooth": "Bluetooth and S Pen",
    "boot": "Booting and dual boot",
    "fingerprint": "Fingerprint",
    "audio": "Audio",
    "usb": "USB",
    "sleep": "Sleep",
    "screen": "Screen and touch",
    "sensors": "Sensors",
    "battery": "Battery and charging",
    "thermal": "Temperature and performance",
    "camera": "Cameras",
    "keyboard": "Keyboard cover",
    "companion": "Galaxy Companion",
    "journal": "Full journal of this boot",
}

DETAILS = {
    "wifi": "Wi-Fi logs, Wi-Fi in sleep and whether it worked. Network names are replaced.",
    "bluetooth": "Bluetooth logs and the S Pen's connection.",
    "boot": "Boot logs, dual boot, and whether Android can be started.",
    "fingerprint": "Fingerprint logs, a reader test and the files it needs.",
    "audio": "Speaker and microphone logs and the speaker calibration.",
    "usb": "USB, adb and MTP logs and the USB data switch.",
    "sleep": "Sleep logs and wake-up statistics.",
    "screen": "Display, touchscreen and GNOME Shell logs.",
    "sensors": "Sensor logs and a snapshot of the readings.",
    "battery": "Battery, charger and charge limit state.",
    "thermal": "Temperatures, CPU and GPU frequencies and running processes.",
    "camera": "Camera logs and the cameras found.",
    "keyboard": "Cover keyboard logs and input devices.",
    "companion": "Galaxy Companion's logs and settings.",
    "journal": "Everything logged since the tablet started. Large.",
}


def available(helper=HELPER):
    return helper.exists()


def parse_progress(line):
    """(done, total, label) from a "step N/M area: what" line, else None."""
    if not line.startswith("step "):
        return None
    try:
        count, label = line[5:].split(" ", 1)
        done, total = (int(x) for x in count.split("/"))
    except ValueError:
        return None
    return done, total, label
