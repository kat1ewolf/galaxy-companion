# SPDX-License-Identifier: MIT
"""Sleep mode: light sleep (s2idle) or deep sleep, a Developer setting.

On the Galaxy Tab S9+ the port always uses light sleep.  The SoC reaches its
deepest state (CX collapse) in it, so deep sleep saves no battery, and deep
sleep has failed to wake on this tablet.  Deep sleep stays available for
debugging only: the switch creates `DEEP_FILE`, which the port's
`ubuntu-gts9u-sleep-mode` reads at boot, and the helper also selects the mode
at once through `/sys/power/mem_sleep`.

Changing it goes through pkexec and galaxy-companion-sleep-mode.
"""
from pathlib import Path

MEM_SLEEP = Path("/sys/power/mem_sleep")
DEEP_FILE = Path("/var/lib/ubuntu-gts9u/allow-deep-sleep")
HELPER = "/usr/libexec/galaxy-companion-sleep-mode"

LIGHT = "s2idle"
DEEP = "deep"


def parse(text):
    """`/sys/power/mem_sleep` -> (offered states, the selected one or None)."""
    offered, selected = [], None
    for word in (text or "").split():
        if word.startswith("[") and word.endswith("]"):
            word = word[1:-1]
            selected = word
        if word:
            offered.append(word)
    return offered, selected


def read_mem_sleep(path=MEM_SLEEP):
    try:
        return parse(path.read_text())
    except OSError:
        return [], None


def available(path=MEM_SLEEP):
    """The switch means something only when the kernel offers both states."""
    offered, _selected = read_mem_sleep(path)
    return LIGHT in offered and DEEP in offered


def deep_allowed(path=DEEP_FILE):
    return path.exists()


def in_use(path=MEM_SLEEP):
    return read_mem_sleep(path)[1]
