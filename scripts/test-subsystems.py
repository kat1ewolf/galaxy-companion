#!/usr/bin/env python3
"""Subsystems: FEX configuration, support checks and binfmt state."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/galaxy-companion/usr/lib/galaxy-companion"))
from galaxy_companion import subsystems as s  # noqa: E402


class ConfigTests(unittest.TestCase):
    def test_round_trip_every_setting(self):
        for ordering in s.ORDERING:
            for graphics in s.GRAPHICS:
                settings = s.X86Settings(ordering=ordering, graphics=graphics)
                self.assertEqual(s.parse_config(s.format_config(settings)), settings)

    def test_rootfs_always_named(self):
        document = json.loads(s.format_config(s.X86Settings()))
        self.assertEqual(document["Config"]["RootFS"], "default.erofs")
        self.assertNotIn("ThunksDB", document)

    def test_host_graphics_enables_gl_and_vulkan_thunks(self):
        document = json.loads(s.format_config(s.X86Settings(graphics="host")))
        self.assertEqual(document["ThunksDB"], {"GL": 1, "Vulkan": 1})

    def test_fast_turns_tso_off(self):
        config = json.loads(s.format_config(s.X86Settings(ordering="fast")))["Config"]
        self.assertEqual(config["TSOEnabled"], "0")

    def test_unreadable_config_gives_defaults(self):
        self.assertEqual(s.parse_config("not json"), s.X86Settings())
        self.assertEqual(s.parse_config("[]"), s.X86Settings())


class SupportTests(unittest.TestCase):
    def test_needs_arm64_4k_and_dnf(self):
        self.assertEqual(s.x86_supported("aarch64", 4096, "/usr/bin/dnf"), (True, ""))
        self.assertEqual(s.x86_supported("x86_64", 4096, "/usr/bin/dnf")[1], "not-arm64")
        self.assertEqual(s.x86_supported("aarch64", 16384, "/usr/bin/dnf")[1], "page-size")
        self.assertEqual(s.x86_supported("aarch64", 4096, "")[1], "no-dnf")


class BinfmtTests(unittest.TestCase):
    def test_registered_and_masked(self):
        with tempfile.TemporaryDirectory() as proc, tempfile.TemporaryDirectory() as etc:
            Path(proc, "FEX-x86_64").write_text("enabled\ninterpreter /usr/bin/FEX\n")
            Path(proc, "qemu-x86_64").write_text("disabled\n")
            self.assertTrue(s.binfmt_registered("FEX-x86_64", Path(proc)))
            self.assertFalse(s.binfmt_registered("qemu-x86_64", Path(proc)))
            self.assertFalse(s.binfmt_registered("FEX-x86", Path(proc)))
            self.assertFalse(s.masked("FEX-x86_64", Path(etc)))
            Path(etc, "FEX-x86_64.conf").write_text(s.MASK_MARKER + "\n")
            self.assertTrue(s.masked("FEX-x86_64", Path(etc)))

    def test_sizes(self):
        self.assertEqual(s.human_size(1_800_000_000), "1.8 GB")
        self.assertEqual(s.human_size(9_400_000), "9.4 MB")


if __name__ == "__main__":
    unittest.main()
