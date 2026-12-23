#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""Mode choice of galaxy_companion.idle_refresh (no D-Bus)."""
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] /
                       "packaging/galaxy-companion/usr/lib/galaxy-companion"))
from galaxy_companion import idle_refresh  # noqa: E402


def mode(mid, w, h, hz, current=False):
    return (mid, w, h, hz, 1.0, [1.0], {"is-current": True} if current else {})


def monitors(rates, current):
    modes = [mode(f"2800x1752@{r}", 2800, 1752, r, r == current) for r in rates]
    return [(("DSI-1", "SDC", "x", "0"), modes, {"is-builtin": True})]


RATES = [120.0, 60.0, 30.0, 24.0, 10.0]

conn, modes = idle_refresh.builtin(monitors(RATES, 120.0))
assert conn == "DSI-1"
assert idle_refresh.plan(modes) == ("2800x1752@120.0", "2800x1752@30.0")
_c, modes = idle_refresh.builtin(monitors(RATES, 60.0))
assert idle_refresh.plan(modes) == ("2800x1752@60.0", "2800x1752@30.0")
# Already at the idle rate or lower: nothing to do.
for rate in (30.0, 24.0, 10.0):
    _c, modes = idle_refresh.builtin(monitors(RATES, rate))
    assert idle_refresh.plan(modes) is None, rate
# Without a 30 Hz mode: the lowest.
_c, modes = idle_refresh.builtin(monitors([120.0, 60.0, 48.0], 120.0))
assert idle_refresh.plan(modes) == ("2800x1752@120.0", "2800x1752@48.0")
# Lowest of the same size only.
modes = [mode("a", 2800, 1752, 120.0, True), mode("b", 1920, 1200, 30.0)]
assert idle_refresh.plan(modes) is None
# No current mode.
assert idle_refresh.plan([mode("a", 1, 1, 60.0)]) is None
# Layout: only the built-in panel's mode changes.
mons = monitors(RATES, 120.0) + [(("HDMI-1", "x", "y", "z"), [mode("ext", 1920, 1080, 60.0, True)], {})]
logical = [(0, 0, 2.0, 0, True, [("DSI-1", "SDC", "x", "0")], {}),
           (1400, 0, 1.0, 0, False, [("HDMI-1", "x", "y", "z")], {})]
cfg = idle_refresh.config_with(logical, "DSI-1", "2800x1752@10.0", mons)
assert cfg[0][5] == [("DSI-1", "2800x1752@10.0", {})]
assert cfg[1][5] == [("HDMI-1", "ext", {})]
# Kernel switch.
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "seamless_refresh"
    assert not idle_refresh.kernel_ready(p)
    p.write_text("N\n")
    assert not idle_refresh.kernel_ready(p)
    p.write_text("Y\n")
    assert idle_refresh.kernel_ready(p)
print("test-idle-refresh: ok")
