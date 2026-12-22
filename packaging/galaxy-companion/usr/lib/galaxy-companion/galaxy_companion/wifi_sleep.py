# SPDX-License-Identifier: MIT
"""Keep Wi-Fi connected in sleep, where the port has the switch.

On the Galaxy Tab S9+ the port's `gts9p-wifi-sleep` keeps the Wi-Fi chip
associated through sleep (Qualcomm DRV: the ADSP holds the PCIe link while
the SoC sleeps) and lets a magic packet or a lost connection wake the
tablet.  The port's helper owns the choice (FLAG, present when on) and
applies it; the battery helper runs it as root.  Off unless the person turns
it on.  The first sleep after turning it on is still an ordinary one: the
Wi-Fi firmware takes the setting when it next starts.
"""
from pathlib import Path
import subprocess

from . import device

HELPER = Path("/usr/libexec/gts9p-wifi-sleep")
FLAG = Path("/var/lib/gts9p-wifi/keep-in-sleep")


def available(helper=HELPER):
    return device.current().has("wifi-sleep") and helper.exists()


def enabled(flag=FLAG):
    return flag.exists()


def set_enabled(enabled, helper=HELPER):
    """Run as root (the battery helper): remember the choice and apply it."""
    subprocess.run([str(helper), "on" if enabled else "off"], check=True,
                   stdout=subprocess.DEVNULL)
