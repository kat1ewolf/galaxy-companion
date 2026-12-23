# SPDX-License-Identifier: MIT
"""Lower the built-in panel's refresh rate while the screen is idle (GNOME).

On a panel that changes its own refresh rate (the S9+'s, with the port's
msm.seamless_refresh), the display can drop to its lowest rate a few seconds
after the last input and come back at once, without the black frame of a
mode-set -- what Android does.  The switch is Mutter's own temporary monitor
configuration: GNOME Settings' choice (monitors.xml) is never touched, and is
put back on the next input.  Nothing happens when the chosen rate is already
the lowest, while an application inhibits idle (video), or with the display
off.  Off unless the person turns it on.
"""
from pathlib import Path

SETTING = "idle-refresh-enabled"
SEAMLESS = Path("/sys/module/msm/parameters/seamless_refresh")
IDLE_MS = 5000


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


def lowest_mode(modes, like):
    """The lowest-refresh mode with the same size as `like`."""
    same = [m for m in modes if (m[1], m[2]) == (like[1], like[2])]
    return min(same, key=lambda m: m[3]) if same else None


def plan(modes):
    """(current, lowest) mode ids when lowering would change anything, else None.

    None also when the chosen rate is already the lowest: the feature then has
    nothing to do (GNOME Settings shows that rate, and it stays).
    """
    cur = current_mode(modes)
    if cur is None:
        return None
    low = lowest_mode(modes, cur)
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
