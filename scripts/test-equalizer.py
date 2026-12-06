#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The Sound page's speaker equalizer: presets, the saved file the port's
WirePlumber script reads, the limits, and what is sent to PipeWire."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] /
                       "packaging/galaxy-companion/usr/lib/galaxy-companion"))
from galaxy_companion import equalizer as eq  # noqa: E402


class Presets(unittest.TestCase):
    def test_every_preset_has_a_gain_per_band_within_limits(self):
        for name, gains in eq.PRESETS.items():
            self.assertEqual(len(gains), len(eq.FREQUENCIES), name)
            for gain in gains:
                self.assertTrue(eq.MIN_DB <= gain <= eq.MAX_DB, (name, gain))

    def test_balanced_is_flat_and_listed_first_custom_last(self):
        self.assertEqual(eq.Settings().gains, eq.FLAT)
        self.assertEqual(eq.CHOICES[0], eq.BALANCED)
        self.assertEqual(eq.CHOICES[-1], eq.CUSTOM)
        self.assertEqual(set(eq.CHOICES), {"balanced", "bass-boost", "smooth", "dynamic",
                                           "clear", "treble-boost", "custom"})

    def test_custom_plays_its_own_gains(self):
        s = eq.Settings(eq.CUSTOM, [1, 2, 3])
        self.assertEqual(s.gains, (1.0, 2.0, 3.0, 0.0, 0.0, 0.0, 0.0, 0.0))
        s.preset = "bass-boost"
        self.assertEqual(s.gains[0], 6.0)
        self.assertEqual(s.custom[:3], (1.0, 2.0, 3.0))   # kept for later


class Limits(unittest.TestCase):
    def test_clamp(self):
        self.assertEqual(eq.clamp(20), eq.MAX_DB)
        self.assertEqual(eq.clamp(-40), eq.MIN_DB)
        self.assertEqual(eq.clamp("x"), 0.0)
        self.assertEqual(eq.clamp(None), 0.0)
        self.assertEqual(eq.clamp(float("nan")), 0.0)
        self.assertEqual(eq.clamp("2.5"), 2.5)


class File(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "gts9p-audio" / "equalizer.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_missing_or_broken_file_is_balanced(self):
        self.assertEqual(eq.load(self.path).preset, eq.BALANCED)
        self.path.parent.mkdir(parents=True)
        self.path.write_text("{not json")
        self.assertEqual(eq.load(self.path).preset, eq.BALANCED)
        self.path.write_text("[1, 2]")
        self.assertEqual(eq.load(self.path).preset, eq.BALANCED)

    def test_round_trip_writes_the_gains_wireplumber_reads(self):
        eq.save(eq.Settings("treble-boost", [4] * 8), self.path)
        data = json.loads(self.path.read_text())
        self.assertEqual(data["preset"], "treble-boost")
        self.assertEqual(data["gains"], [0, 0, 0, 0, 1, 3, 5, 6])
        self.assertEqual(data["custom"], [4.0] * 8)
        back = eq.load(self.path)
        self.assertEqual((back.preset, back.custom), ("treble-boost", (4.0,) * 8))
        self.assertFalse(self.path.with_name("equalizer.json.tmp").exists())

    def test_unknown_preset_and_wild_custom_values_are_tamed(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text(json.dumps({"preset": "loudest", "custom": [99, -99, "a"]}))
        s = eq.load(self.path)
        self.assertEqual(s.preset, eq.BALANCED)
        self.assertEqual(s.custom[:3], (eq.MAX_DB, eq.MIN_DB, 0.0))

    def test_xdg_config_home(self):
        old = os.environ.get("XDG_CONFIG_HOME")
        os.environ["XDG_CONFIG_HOME"] = self.tmp.name
        try:
            self.assertEqual(eq.settings_path(), Path(self.tmp.name) / "gts9p-audio/equalizer.json")
        finally:
            if old is None:
                del os.environ["XDG_CONFIG_HOME"]
            else:
                os.environ["XDG_CONFIG_HOME"] = old


class Apply(unittest.TestCase):
    def test_props_name_both_channels_of_every_band(self):
        text = eq.props([6, 0, 0, 0, 0, 0, 0, -10])
        self.assertTrue(text.startswith("{ params = [ ") and text.endswith(" ] }"))
        self.assertIn('"u1L:Gain" 6.00 "u1R:Gain" 6.00', text)
        self.assertIn('"u8L:Gain" -10.00 "u8R:Gain" -10.00', text)
        self.assertEqual(text.count(":Gain"), 16)

    def test_props_clamp_what_is_sent(self):
        self.assertIn('"u1L:Gain" 6.00', eq.props([50]))

    def test_apply_runs_pw_cli_on_the_speakers_sink(self):
        calls = []
        self.assertTrue(eq.apply(eq.FLAT, runner=lambda argv, **_kw: calls.append(argv)))
        self.assertEqual(calls[0][:4], ["pw-cli", "set-param", "gts9p-speakers", "Props"])

    def test_apply_without_pw_cli(self):
        def missing(*_args, **_kw):
            raise FileNotFoundError("pw-cli")
        self.assertFalse(eq.apply(eq.FLAT, runner=missing))


class Page(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("GALAXY_COMPANION_GTK_TEST"), "Requires an active GTK session")
    def test_presets_and_bands(self):
        import gi
        gi.require_version("Adw", "1")
        gi.require_version("Gtk", "4.0")
        from gi.repository import Adw, GLib
        Adw.init()
        from galaxy_companion.sound_page import SoundPage
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "equalizer.json"
            applied = []
            page = SoundPage(settings_path=path, applier=applied.append)
            self.assertTrue(page.checks["balanced"].get_active())
            page.checks["bass-boost"].set_active(True)
            self.assertEqual(applied[-1][0], 6.0)
            self.assertEqual(page.scales[0].get_value(), 6.0)
            self.assertEqual(json.loads(path.read_text())["preset"], "bass-boost")
            # Moving a band starts Custom from what was playing.
            page.scales[7].set_value(-3)
            self.assertTrue(page.checks["custom"].get_active())
            context = GLib.MainContext.default()
            deadline = GLib.get_monotonic_time() + 2_000_000
            while page._pending is not None and GLib.get_monotonic_time() < deadline:
                context.iteration(True)
            data = json.loads(path.read_text())
            self.assertEqual(data["preset"], "custom")
            self.assertEqual(data["gains"][0], 6.0)
            self.assertEqual(data["gains"][7], -3.0)
            self.assertEqual(applied[-1][7], -3.0)


if __name__ == "__main__":
    unittest.main()
