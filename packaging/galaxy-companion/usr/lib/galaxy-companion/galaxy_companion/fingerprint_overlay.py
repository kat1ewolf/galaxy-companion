# SPDX-License-Identifier: MIT
"""Logic of the generic fingerprint target overlay, kept free of GTK.

galaxy-companion-fingerprint-overlay draws the target when no desktop
integration has claimed FingerprintTarget1 (docs/dbus-api.md).  What it has
to get right lives here so that it can be tested without a compositor:

* where the sensor is on the output, whatever its rotation and scale;
* the darkening handshake: dim, wait until that frame is *presented*, and
  only then tell the service (which tells the driver to raise the panel's
  global high brightness).
"""
import json
import shutil
import subprocess

# wl_output transforms that matter here: rotations counter-clockwise.
NORMAL, ROTATE_90, ROTATE_180, ROTATE_270 = 0, 1, 2, 3


def rotate_rect(rect, panel, transform):
    """The sensor rectangle in the rotated output's physical pixels.

    rect: (x, y, w, h) in the panel's natural orientation; panel: (W, H).
    """
    x, y, w, h = rect
    width, height = panel
    transform %= 4
    if transform == NORMAL:
        return (x, y, w, h)
    if transform == ROTATE_90:
        return (y, width - x - w, h, w)
    if transform == ROTATE_180:
        return (width - x - w, height - y - h, w, h)
    return (height - y - h, x, h, w)


def logical_rect(rect, panel, transform, logical_size):
    """The rectangle in the output's logical (GTK) coordinates."""
    rotated = rotate_rect(rect, panel, transform)
    width, height = panel
    out_w, out_h = (height, width) if transform % 2 else (width, height)
    sx = logical_size[0] / out_w
    sy = logical_size[1] / out_h
    x, y, w, h = rotated
    return (x * sx, y * sy, w * sx, h * sy)


def guess_transform(panel, logical_size):
    """Without the compositor's word: portrait panel shown landscape is 90°."""
    portrait = panel[0] < panel[1]
    shown_portrait = logical_size[0] < logical_size[1]
    return NORMAL if portrait == shown_portrait else ROTATE_90


_HYPR_TRANSFORMS = {0: NORMAL, 1: ROTATE_90, 2: ROTATE_180, 3: ROTATE_270}
_SWAY_TRANSFORMS = {"normal": NORMAL, "90": ROTATE_90, "180": ROTATE_180, "270": ROTATE_270}


def compositor_transform(connector, run=subprocess.run):
    """The output's rotation from Hyprland or Sway, None when neither says."""
    try:
        if shutil.which("hyprctl"):
            data = json.loads(run(["hyprctl", "-j", "monitors"], capture_output=True,
                                  text=True, timeout=2).stdout or "[]")
            for monitor in data:
                if monitor.get("name") == connector:
                    return _HYPR_TRANSFORMS.get(int(monitor.get("transform", 0)) % 4)
        if shutil.which("swaymsg"):
            data = json.loads(run(["swaymsg", "-r", "-t", "get_outputs"], capture_output=True,
                                  text=True, timeout=2).stdout or "[]")
            for output in data:
                if output.get("name") == connector:
                    return _SWAY_TRANSFORMS.get(str(output.get("transform", "normal")).replace("flipped-", ""))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


class Shade:
    """The darkening handshake for one light request.

    request(token, frame) when LightRequested arrives and the dimmed frame has
    been queued as frame number `frame`; presented(frame, time) for each frame
    the compositor reports as shown.  `ready` is the token to send once, after
    which it is cleared; `expired()` drops a request older than the driver's
    one-second limit.
    """

    LIMIT_US = 1_000_000

    def __init__(self):
        self.token = 0
        self.frame = None
        self.since = 0
        self.ready = 0
        self.dim = False

    def request(self, token, frame, now):
        self.token, self.frame, self.since, self.ready = token, frame, now, 0
        self.dim = True

    def presented(self, frame, presentation_time):
        if self.token and self.frame is not None and frame >= self.frame and presentation_time > 0:
            self.ready, self.token, self.frame = self.token, 0, None

    def take(self):
        token, self.ready = self.ready, 0
        return token

    def expired(self, now):
        if self.token and now - self.since >= self.LIMIT_US:
            self.token, self.frame = 0, None
            return True
        return False

    def release(self):
        self.token, self.frame, self.ready = 0, None, 0
        self.dim = False
