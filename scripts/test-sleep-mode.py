#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Developer settings: the sleep mode backend and its root helper."""
import importlib.machinery
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packaging/galaxy-companion"
sys.path.insert(0, str(PACKAGE / "usr/lib/galaxy-companion"))

from galaxy_companion import device, sleep_mode  # noqa: E402


def load_helper():
    path = PACKAGE / "usr/libexec/galaxy-companion-sleep-mode"
    loader = importlib.machinery.SourceFileLoader("galaxy_companion_sleep_mode_helper", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class ParseTests(unittest.TestCase):
    def test_selected_and_offered(self):
        self.assertEqual(sleep_mode.parse("[s2idle] deep\n"), (["s2idle", "deep"], "s2idle"))
        self.assertEqual(sleep_mode.parse("s2idle [deep]\n"), (["s2idle", "deep"], "deep"))
        self.assertEqual(sleep_mode.parse("[s2idle]\n"), (["s2idle"], "s2idle"))
        self.assertEqual(sleep_mode.parse(""), ([], None))

    def test_available_needs_both_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "mem_sleep"
            path.write_text("[s2idle] deep\n")
            self.assertTrue(sleep_mode.available(path))
            self.assertEqual(sleep_mode.in_use(path), "s2idle")
            path.write_text("[s2idle]\n")
            self.assertFalse(sleep_mode.available(path))
            self.assertFalse(sleep_mode.available(Path(tmp) / "missing"))
            self.assertIsNone(sleep_mode.in_use(Path(tmp) / "missing"))


class HelperTests(unittest.TestCase):
    def setUp(self):
        self.helper = load_helper()
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.deep_file = base / "state" / "allow-deep-sleep"
        self.mem_sleep = base / "mem_sleep"
        self.mem_sleep.write_text("[s2idle] deep\n")

    def tearDown(self):
        self.tmp.cleanup()

    def run_helper(self, *argv, root=True):
        stderr = io.StringIO()
        with mock.patch("os.geteuid", return_value=0 if root else 1000), redirect_stderr(stderr):
            try:
                self.helper.main(list(argv), self.deep_file, self.mem_sleep)
            except SystemExit as stop:
                return stop.code, stderr.getvalue()
        return 0, stderr.getvalue()

    def test_deep_then_light(self):
        self.assertEqual(self.run_helper("set", "deep")[0], 0)
        self.assertTrue(self.deep_file.exists())
        self.assertEqual(self.mem_sleep.read_text(), "deep\n")
        self.mem_sleep.write_text("s2idle [deep]\n")  # what sysfs shows afterwards
        self.assertEqual(self.run_helper("set", "light")[0], 0)
        self.assertFalse(self.deep_file.exists())
        self.assertEqual(self.mem_sleep.read_text(), "s2idle\n")
        # Already light: still fine.
        self.mem_sleep.write_text("[s2idle] deep\n")
        self.assertEqual(self.run_helper("set", "light")[0], 0)

    def test_refuses_bad_arguments(self):
        for argv in ((), ("set",), ("set", "mem"), ("set", "../../etc/x"), ("get", "deep"),
                     ("set", "deep", "extra")):
            code, _err = self.run_helper(*argv)
            self.assertEqual(code, 2, argv)
        self.assertFalse(self.deep_file.exists())

    def test_refuses_without_root(self):
        code, err = self.run_helper("set", "deep", root=False)
        self.assertEqual(code, 1)
        self.assertIn("pkexec", err)
        self.assertFalse(self.deep_file.exists())

    def test_kernel_without_deep(self):
        self.mem_sleep.write_text("[s2idle]\n")
        code, err = self.run_helper("set", "deep")
        self.assertEqual(code, 1)
        self.assertIn("does not offer deep", err)


class ProfileTests(unittest.TestCase):
    def test_feature_known_and_only_on_the_s9_plus(self):
        self.assertIn("sleep-mode", device.FEATURES)
        devices = PACKAGE / "usr/share/galaxy-companion/devices"
        listed = {path.stem for path in devices.glob("*.json")
                  if "sleep-mode" in json.loads(path.read_text()).get("features", ())}
        self.assertEqual(listed, {"gts9pwifi"})

    def test_policy_names_the_helper(self):
        policy = (PACKAGE / "usr/share/polkit-1/actions"
                  / "io.github.agcarbajo.GalaxyCompanion.SleepMode.policy").read_text()
        self.assertIn("/usr/libexec/galaxy-companion-sleep-mode", policy)


if __name__ == "__main__":
    unittest.main()
