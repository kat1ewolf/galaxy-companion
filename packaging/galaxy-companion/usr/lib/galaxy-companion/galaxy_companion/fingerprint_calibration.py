# SPDX-License-Identifier: MIT
"""Which fingerprint optical data (egoptbds.dat) the reader uses.

The port's gts9p-fingerprint-calibration helper keeps the answer in a
world-readable status file: "generic" while the packaged file (from another
S9+) is in use, otherwise "android" (copied by the dual-boot app from One
UI's /data/vendor/biometrics/meta), "file" (picked here) or "efs".  The
dual-boot app leaves Android's copy in the helper's inbox; the next boot
imports it, which is how Android clears the warning shown here.
"""
import json
from pathlib import Path

HELPER = Path("/usr/libexec/gts9p-fingerprint-calibration")
STATUS = Path("/var/lib/gts9p-fingerprint/status.json")
NAME = "egoptbds.dat"
SETTING = "fingerprint-generic-warning"


def available(helper=HELPER):
    return helper.exists()


def status(path=STATUS):
    """The helper's status dict, or {} before it has run."""
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def generic(path=STATUS):
    return bool(status(path).get("generic"))


def source(path=STATUS):
    return status(path).get("source") or "unknown"
