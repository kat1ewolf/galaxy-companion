# SPDX-License-Identifier: MIT
"""USB data over the USB-C port: Android's "USB data" switch.

Off, the tablet offers nothing to a connected computer (no file access, no
USB debugging) and accepts no USB devices; it still charges.  The device's
gadget manager (gts9p-usb-gadget on the Galaxy Tab S9+) keeps the setting in
its own /var and applies it after boot, so the bootloader, an early boot and
Android are never affected.  Changing it goes through pkexec and
galaxy-companion-usb-data.
"""
from pathlib import Path

MANAGER = Path("/usr/libexec/gts9p-usb-gadget")
DISABLED = Path("/var/lib/gts9p-usb/data-disabled")
HELPER = "/usr/libexec/galaxy-companion-usb-data"


def available(manager=MANAGER):
    return manager.exists()


def enabled(flag=DISABLED):
    return not flag.exists()
