#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""App size (Subsystems → Android settings): Droidloom's density-v1.json."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/galaxy-companion/usr/lib/galaxy-companion"))
from galaxy_companion import i18n, subsystems, subsystems_page  # noqa: E402


class DensityTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.file = Path(self.folder.name) / "droidloom/density-v1.json"

    def tearDown(self):
        self.folder.cleanup()

    def test_missing_file_is_droidloom_default(self):
        self.assertEqual(subsystems.android_density(self.file), 230)

    def test_set_creates_the_file(self):
        subsystems.set_android_density(160, self.file)
        self.assertEqual(json.loads(self.file.read_text()), {"dpiPerScale": 160})
        self.assertEqual(subsystems.android_density(self.file), 160)

    def test_set_keeps_per_display_sizes(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text('{"dpiPerScale": 230, "outputs": {"DP-1": 200}}')
        subsystems.set_android_density(128, self.file)
        self.assertEqual(json.loads(self.file.read_text()),
                         {"dpiPerScale": 128, "outputs": {"DP-1": 200}})

    def test_broken_file_is_left_alone(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text("not json")
        with self.assertRaises(ValueError):
            subsystems.set_android_density(160, self.file)
        self.assertEqual(self.file.read_text(), "not json")
        self.assertEqual(subsystems.android_density(self.file), 230)

    def test_out_of_range_reads_as_default(self):
        self.file.parent.mkdir(parents=True)
        self.file.write_text('{"dpiPerScale": 5000}')
        self.assertEqual(subsystems.android_density(self.file), 230)

    def test_one_label_per_size_all_translated(self):
        self.assertEqual(len(subsystems_page.ANDROID_SIZE_LABELS), len(subsystems.ANDROID_DENSITIES))
        self.assertEqual(list(subsystems.ANDROID_DENSITIES), sorted(subsystems.ANDROID_DENSITIES))
        self.assertIn(160, subsystems.ANDROID_DENSITIES)
        self.assertEqual(subsystems.ANDROID_DENSITIES[-1], subsystems.ANDROID_DENSITY_DEFAULT)
        for label in subsystems_page.ANDROID_SIZE_LABELS + ("App size",):
            self.assertIn(label, i18n.TRANSLATIONS)


if __name__ == "__main__":
    unittest.main()
