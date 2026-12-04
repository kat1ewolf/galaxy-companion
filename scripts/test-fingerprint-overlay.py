#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The generic fingerprint overlay's geometry and darkening handshake."""
import ast
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/galaxy-companion/usr/lib/galaxy-companion"))

from galaxy_companion import fingerprint_overlay as fo  # noqa: E402

PANEL = (1752, 2800)
SENSOR = (798, 2583, 156, 155)


class GeometryTests(unittest.TestCase):
    def test_rotations_keep_the_sensor_inside_the_output(self):
        for transform in range(4):
            x, y, w, h = fo.rotate_rect(SENSOR, PANEL, transform)
            out_w, out_h = (PANEL[1], PANEL[0]) if transform % 2 else PANEL
            self.assertTrue(0 <= x and x + w <= out_w and 0 <= y and y + h <= out_h, transform)
            self.assertEqual(sorted((w, h)), sorted(SENSOR[2:]))

    def test_four_turns_are_the_identity(self):
        rect, panel = SENSOR, PANEL
        for _ in range(4):
            rect = fo.rotate_rect(rect, panel, fo.ROTATE_90)
            panel = (panel[1], panel[0])
        self.assertEqual(rect, SENSOR)

    def test_180_is_point_symmetric(self):
        x, y, w, h = fo.rotate_rect(SENSOR, PANEL, fo.ROTATE_180)
        self.assertEqual((x + w / 2 + SENSOR[0] + SENSOR[2] / 2, y + h / 2 + SENSOR[1] + SENSOR[3] / 2),
                         (PANEL[0], PANEL[1]))

    def test_logical_scale(self):
        # A scale-2 portrait output: everything halves.
        self.assertEqual(fo.logical_rect(SENSOR, PANEL, fo.NORMAL, (876, 1400)),
                         (399.0, 1291.5, 78.0, 77.5))

    def test_guess(self):
        self.assertEqual(fo.guess_transform(PANEL, (1400, 876)), fo.ROTATE_90)
        self.assertEqual(fo.guess_transform(PANEL, (876, 1400)), fo.NORMAL)

    def test_compositor_answers(self):
        class Result:
            def __init__(self, out): self.stdout = out
        hypr = lambda argv, **kw: Result(json.dumps([{"name": "DSI-1", "transform": 3}]))
        original = fo.shutil.which
        try:
            fo.shutil.which = lambda name: "/usr/bin/" + name if name == "hyprctl" else None
            self.assertEqual(fo.compositor_transform("DSI-1", run=hypr), fo.ROTATE_270)
            self.assertIsNone(fo.compositor_transform("HDMI-A-1", run=hypr))
            fo.shutil.which = lambda name: None
            self.assertIsNone(fo.compositor_transform("DSI-1", run=hypr))
        finally:
            fo.shutil.which = original


class ShadeTests(unittest.TestCase):
    def test_presented_only_after_the_dimmed_frame(self):
        shade = fo.Shade()
        shade.request(1000, frame=10, now=1000)
        self.assertTrue(shade.dim)
        shade.presented(9, 5000)          # an earlier frame
        self.assertEqual(shade.take(), 0)
        shade.presented(10, 0)            # not yet shown
        self.assertEqual(shade.take(), 0)
        shade.presented(10, 6000)
        self.assertEqual(shade.take(), 1000)
        self.assertEqual(shade.take(), 0, "sent once")
        self.assertTrue(shade.dim, "stays dark until released")
        shade.release()
        self.assertFalse(shade.dim)

    def test_a_stale_request_expires(self):
        shade = fo.Shade()
        shade.request(7, frame=3, now=0)
        self.assertFalse(shade.expired(999_999))
        self.assertTrue(shade.expired(1_000_000))
        shade.presented(3, 10)
        self.assertEqual(shade.take(), 0)


class ProgramTests(unittest.TestCase):
    def test_program_parses_and_profile_has_geometry(self):
        ast.parse((ROOT / "packaging/galaxy-companion/usr/libexec/galaxy-companion-fingerprint-overlay").read_text())
        profile = json.loads((ROOT / "packaging/galaxy-companion/usr/share/galaxy-companion/devices/gts9pwifi.json").read_text())
        self.assertEqual(profile["fingerprint"]["panel"], list(PANEL))
        self.assertEqual(profile["fingerprint"]["sensor_rect"], list(SENSOR))


if __name__ == "__main__":
    unittest.main()
