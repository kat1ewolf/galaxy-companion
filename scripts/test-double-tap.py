#!/usr/bin/env python3
"""Double tap to wake: saved choice and driver switch."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("GALAXY_COMPANION_DEVICE", "gts9pwifi")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/galaxy-companion/usr/lib/galaxy-companion"))
from galaxy_companion import double_tap  # noqa: E402


class DoubleTapTests(unittest.TestCase):
    def test_profile_names_the_driver_switch(self):
        self.assertEqual(str(double_tap.parameter()),
                         "/sys/module/stm_fts1ba90a/parameters/double_tap_wake")

    def test_off_without_a_saved_choice(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(double_tap.load(Path(tmp, "missing.json")))

    def test_save_and_apply(self):
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp, "double-tap.json")
            switch = Path(tmp, "double_tap_wake")
            switch.write_text("N\n")
            double_tap.save(True, state)
            self.assertTrue(double_tap.load(state))
            with patch.object(double_tap, "parameter", return_value=switch):
                self.assertEqual(double_tap.apply(True), "double tap to wake on")
                self.assertEqual(switch.read_text(), "Y\n")
                self.assertIsNone(double_tap.apply(True))  # already on


if __name__ == "__main__":
    unittest.main()
