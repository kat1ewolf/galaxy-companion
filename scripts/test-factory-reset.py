#!/usr/bin/env python3
"""Factory reset: which accounts and Bluetooth entries are erased."""
import importlib.machinery
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "packaging/galaxy-companion/usr/libexec/galaxy-companion-factory-reset"
loader = importlib.machinery.SourceFileLoader("factory_reset", str(HELPER))
spec = importlib.util.spec_from_loader(loader.name, loader)
reset = importlib.util.module_from_spec(spec)
loader.exec_module(reset)


class FactoryResetTests(unittest.TestCase):
    def test_only_regular_accounts(self):
        passwd = [
            "root:x:0:0:root:/root:/bin/bash",
            "gdm:x:42:42::/var/lib/gdm:/sbin/nologin",
            "novawolf:x:1000:1000::/home/novawolf:/bin/bash",
            "second:x:1001:1001::/home/second:/bin/bash",
            "gdm-greeter:x:60578:60578::/:/sbin/nologin",
            "nobody:x:65534:65534::/:/sbin/nologin",
            "broken line",
        ]
        self.assertEqual(reset.regular_users(passwd), ["novawolf", "second"])

    def test_bluetooth_keeps_adapter_settings(self):
        with tempfile.TemporaryDirectory() as root:
            adapter = Path(root, "BC:32:B2:E4:61:1C")
            (adapter / "28:8E:B9:04:46:4A").mkdir(parents=True)
            (adapter / "cache").mkdir()
            (adapter / "cache" / "28:8E:B9:04:46:4A").write_text("x")
            (adapter / "settings").write_text("x")
            self.assertEqual(reset.bluetooth_pairings(Path(root)), 1)
            self.assertEqual(sorted(p.name for p in adapter.iterdir()), ["cache", "settings"])
            self.assertEqual(list((adapter / "cache").iterdir()), [])

    def test_keeps_the_way_back_to_android(self):
        erased = " ".join(reset.CLEAR_CONTENTS + reset.REMOVE_FILES)
        self.assertNotIn("boot-sets", erased)
        self.assertNotIn("/usr", erased)


if __name__ == "__main__":
    unittest.main()
