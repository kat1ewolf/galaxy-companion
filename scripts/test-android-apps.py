#!/usr/bin/env python3
"""Android subsystem: support checks, Droidloom's cell, and parsing what
Android's package manager reports."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/galaxy-companion/usr/lib/galaxy-companion"))
from galaxy_companion import android_apps as a  # noqa: E402
from galaxy_companion import subsystems as s  # noqa: E402

# From Android 17 in Droidloom on the Galaxy Tab S9+ (dumpsys package).
DUMPSYS = """Packages:
  Package [com.example.notes] (5c1fa42):
    versionCode=42 minSdk=26 targetSdk=35
    versionName=3.1.4
    firstInstallTime=2026-12-08 03:28:25
    lastUpdateTime=2026-12-09 10:00:01
    install permissions:
      android.permission.INTERNET: granted=true
    User 0: ceDataInode=0 installed=true
      runtime permissions:
        android.permission.POST_NOTIFICATIONS: granted=true, flags=[ SYSTEM_FIXED|GRANTED_BY_DEFAULT]
        android.permission.CAMERA: granted=false, flags=[ USER_SENSITIVE_WHEN_GRANTED]
        android.permission.READ_MEDIA_IMAGES: granted=true, flags=[ USER_SET]

Queries:
"""

DISKSTATS = """Latency: 0ms [512B Data Write]
Package Names: ["com.example.notes","com.example.other"]
App Sizes: [8599849,100]
App Data Sizes: [4096,0]
Cache Sizes: [512,0]
"""


class SupportTests(unittest.TestCase):
    def test_needs_a_known_architecture_dnf_and_binder(self):
        self.assertEqual(s.android_supported("aarch64", "/usr/bin/dnf", True), (True, ""))
        self.assertEqual(s.android_supported("x86_64", "/usr/bin/dnf", True), (True, ""))
        self.assertEqual(s.android_supported("riscv64", "/usr/bin/dnf", True)[1], "architecture")
        self.assertEqual(s.android_supported("aarch64", "", True)[1], "no-dnf")
        self.assertEqual(s.android_supported("aarch64", "/usr/bin/dnf", False)[1], "no-binder")

    def test_binder_from_binderfs_or_the_driver(self):
        with tempfile.TemporaryDirectory() as proc, tempfile.TemporaryDirectory() as sys_:
            Path(proc, "filesystems").write_text("nodev\tproc\n")
            self.assertFalse(s.binder_available(Path(proc), Path(sys_)))
            Path(sys_, "class/misc/binder").mkdir(parents=True)
            self.assertTrue(s.binder_available(Path(proc), Path(sys_)))
            Path(proc, "filesystems").write_text("nodev\tbinder\n")
            self.assertTrue(s.binder_available(Path(proc), Path("/nonexistent")))

    def test_masked_service(self):
        with tempfile.TemporaryDirectory() as etc:
            self.assertFalse(s.service_masked("droidloomd.service", Path(etc)))
            os.symlink("/dev/null", Path(etc, "droidloomd.service"))
            self.assertTrue(s.service_masked("droidloomd.service", Path(etc)))

    def test_cell_owner_and_google_apps(self):
        with tempfile.TemporaryDirectory() as tmp:
            cell = Path(tmp, "cell.json")
            self.assertIsNone(s.cell_owner(cell))
            cell.write_text(json.dumps({"host_uid": 1000}))
            self.assertEqual(s.cell_owner(cell), 1000)
            self.assertFalse(s.cell_gapps(cell))
            cell.write_text(json.dumps({"host_uid": 1000,
                                        "gapps_dir": "/usr/lib/droidloom/addons/gapps"}))
            self.assertTrue(s.cell_gapps(cell))
            cell.write_text("{broken")
            self.assertIsNone(s.cell_owner(cell))

    def test_alarm_wakes_only_with_all(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "host-wake-alarms")
            self.assertFalse(s.alarm_wakes(path))
            path.write_text("all\n")
            self.assertTrue(s.alarm_wakes(path))
            path.write_text("clocks\n")
            self.assertFalse(s.alarm_wakes(path))

    def test_android_data_folder(self):
        self.assertEqual(s.android_data(1000, Path("/var/lib/droidloom/users")),
                         Path("/var/lib/droidloom/users/1000/data"))


class ParsingTests(unittest.TestCase):
    def test_packages(self):
        self.assertEqual(a.parse_packages("package:b.app\npackage:a.app\n\nnoise\n"),
                         ["a.app", "b.app"])

    def test_dumpsys(self):
        details = a.parse_dumpsys("com.example.notes", DUMPSYS)
        self.assertEqual(details.version, "3.1.4")
        self.assertEqual(details.installed, "2026-12-08 03:28:25")
        self.assertEqual(details.updated, "2026-12-09 10:00:01")
        names = {p.short: (p.granted, p.fixed) for p in details.permissions}
        self.assertEqual(names, {"POST_NOTIFICATIONS": (True, True), "CAMERA": (False, False),
                                 "READ_MEDIA_IMAGES": (True, False)})
        # Install-time permissions are not the user's to change.
        self.assertNotIn("INTERNET", names)

    def test_diskstats(self):
        self.assertEqual(a.parse_diskstats("com.example.notes", DISKSTATS), (8599849, 4096, 512))
        self.assertEqual(a.parse_diskstats("com.missing", DISKSTATS), (-1, -1, -1))
        self.assertEqual(a.parse_diskstats("com.example.notes", "nothing"), (-1, -1, -1))

    def test_desktop_labels(self):
        with tempfile.TemporaryDirectory() as apps:
            Path(apps, "droidloom-notes.desktop").write_text(
                "[Desktop Entry]\nName=Notes\nIcon=droidloom-notes\n"
                "Exec=droidloomctl launch com.example.notes\nStartupWMClass=com.example.notes\n")
            Path(apps, "other.desktop").write_text("[Desktop Entry]\nName=Other\nStartupWMClass=x\n")
            self.assertEqual(a.desktop_labels([apps]),
                             {"com.example.notes": ("Notes", "droidloom-notes")})


if __name__ == "__main__":
    unittest.main()
