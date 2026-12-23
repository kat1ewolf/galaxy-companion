# SPDX-License-Identifier: MIT
"""Lower the built-in panel's refresh rate while the screen is idle (GNOME).

On a panel that changes its own refresh rate (the S9+'s, with the port's
msm.seamless_refresh), the display can drop to IDLE_HZ a few seconds after
the last input and come back at once, without the black frame of a mode-set
-- what Android does.  30 Hz, not the lowest rate: on the S9+ 60 and 30 Hz
use the panel's real 60 Hz drive (about 600 mW less than 120 Hz on a static
screen), while 24 and 10 Hz only repeat frames at the 120 Hz drive and save
nothing.  The switch is Mutter's own temporary monitor
configuration: GNOME Settings' choice (monitors.xml) is never touched, and is
put back on the next input.  Nothing happens when the chosen rate is already
IDLE_HZ or lower, while an application inhibits idle (video), or with the display
off.  Off unless the person turns it on.
"""
from pathlib import Path

SETTING = "idle-refresh-enabled"
SEAMLESS = Path("/sys/module/msm/parameters/seamless_refresh")
IDLE_MS = 5000
IDLE_HZ = 30.0


def kernel_ready(path=SEAMLESS):
    """The kernel switches refresh rates without a mode-set (no black frame)."""
    try:
        return path.read_text().strip() == "Y"
    except OSError:
        return False


def builtin(monitors):
    """(connector, modes) of the built-in panel in GetCurrentState's list."""
    for spec, modes, props in monitors:
        if props.get("is-builtin") or spec[0].startswith(("DSI", "eDP")):
            return spec[0], modes
    return None, []


def current_mode(modes):
    for mode in modes:
        if mode[6].get("is-current"):
            return mode
    return None


def idle_mode(modes, like):
    """The mode to idle in, same size as `like`: IDLE_HZ, else the lowest."""
    same = [m for m in modes if (m[1], m[2]) == (like[1], like[2])]
    if not same:
        return None
    at = [m for m in same if abs(m[3] - IDLE_HZ) < 0.5]
    return at[0] if at else min(same, key=lambda m: m[3])


def plan(modes):
    """(current, idle) mode ids when lowering would change anything, else None.

    None also when the chosen rate is already the idle rate or lower: the
    feature then has nothing to do (GNOME Settings shows that rate, and it
    stays).
    """
    cur = current_mode(modes)
    if cur is None:
        return None
    low = idle_mode(modes, cur)
    if low is None or low[3] >= cur[3] - 0.5:
        return None
    return cur[0], low[0]


def config_with(logical, connector, mode_id, monitors):
    """ApplyMonitorsConfig's logical monitors, `connector` set to `mode_id`."""
    current = {spec[0]: (current_mode(modes) or modes[0])[0] for spec, modes, _p in monitors}
    config = []
    for x, y, scale, transform, primary, mons, _props in logical:
        entries = [(c, mode_id if c == connector else current[c], {}) for c, *_rest in mons]
        config.append((x, y, scale, transform, primary, entries))
    return config
