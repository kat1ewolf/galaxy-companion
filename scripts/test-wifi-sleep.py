#!/usr/bin/env python3
"""Keep Wi-Fi connected in sleep: profile feature, saved choice and helper call."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("GALAXY_COMPANION_DEVICE", "gts9pwifi")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/galaxy-companion/usr/lib/galaxy-companion"))
from galaxy_companion import device, wifi_sleep  # noqa: E402


class WifiSleepTests(unittest.TestCase):
    def test_profile_lists_the_feature(self):
        self.assertTrue(device.current().has("wifi-sleep"))

    def test_needs_the_port_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            helper = Path(tmp, "gts9p-wifi-sleep")
            self.assertFalse(wifi_sleep.available(helper))
            helper.write_text("#!/bin/sh\n")
            self.assertTrue(wifi_sleep.available(helper))

    def test_choice_is_the_port_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            flag = Path(tmp, "keep-in-sleep")
            self.assertFalse(wifi_sleep.enabled(flag))
            flag.touch()
            self.assertTrue(wifi_sleep.enabled(flag))

    def test_set_runs_the_port_helper(self):
        with patch("subprocess.run") as run:
            wifi_sleep.set_enabled(True, Path("/x/gts9p-wifi-sleep"))
            wifi_sleep.set_enabled(False, Path("/x/gts9p-wifi-sleep"))
        self.assertEqual([c.args[0] for c in run.call_args_list],
                         [["/x/gts9p-wifi-sleep", "on"], ["/x/gts9p-wifi-sleep", "off"]])


if __name__ == "__main__":
    unittest.main()
