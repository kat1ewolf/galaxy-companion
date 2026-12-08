#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Battery readings, the threshold charge limit, fast charging and the S Pen
information, against fake sysfs, on the Galaxy Tab S9+ profile."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packaging/galaxy-companion/usr/lib/galaxy-companion"
os.environ["GALAXY_COMPANION_DEVICE"] = "gts9pwifi"
sys.path.insert(0, str(PACKAGE))
from galaxy_companion import battery_info, charge_limit, device, fast_charge, spen_info  # noqa: E402


def write(directory, **values):
    directory.mkdir(parents=True, exist_ok=True)
    for name, value in values.items():
        (directory / name).write_text(f"{value}\n")


class ProfileTests(unittest.TestCase):
    def test_s9_plus_matches_and_has_its_features(self):
        with patch.dict(os.environ, {"GALAXY_COMPANION_DEVICE": ""}):
            data = device.match_profile(device.load_profiles(),
                                        ("qcom,sm8550", "samsung,gts9pwifi"), "")
            found = device.build(data, (), "", frozenset())
        self.assertEqual((found.id, found.model), ("gts9pwifi", "SM-X810"))
        for feature in ("spen", "spen-dock", "spen-remote", "haptics", "flashlight", "dual-boot",
                        "battery", "charge-limit", "fast-charge"):
            self.assertTrue(found.has(feature), feature)
        # Cover keyboards (untested) and double tap; no port update ZIPs.
        self.assertTrue(found.has("keyboard-cover"))
        self.assertTrue(found.has("double-tap-wake"))
        self.assertFalse(found.has("updates"))
        self.assertEqual([p[0] for p in found.boot_partitions],
                         ["boot", "init_boot", "vendor_boot", "dtbo"])
        self.assertIn("gts9pwifi", found.dual_boot["android_devices"])

    def test_ultra_keeps_its_pages_free_of_the_new_features(self):
        with patch.dict(os.environ, {"GALAXY_COMPANION_DEVICE": "gts9uwifi"}):
            ultra = device.current(refresh=True)
        device.current(refresh=True)
        for feature in ("battery", "charge-limit", "fast-charge"):
            self.assertFalse(ultra.has(feature), feature)


class ThresholdLimitTests(unittest.TestCase):
    def setUp(self):
        device.current(refresh=True)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.battery = self.root / "sm5714-battery"
        write(self.battery, capacity=47, charge_control_start_threshold=95,
              charge_control_end_threshold=100)

    def values(self):
        return (int((self.battery / "charge_control_start_threshold").read_text()),
                int((self.battery / "charge_control_end_threshold").read_text()))

    def test_limit_on_off_and_no_rewrite(self):
        self.assertEqual(charge_limit.apply({"enabled": True, "limit": 80}, root=self.root), "threshold 80")
        self.assertEqual(self.values(), (75, 80))
        # The service calls this every minute: same values, nothing written.
        self.assertIsNone(charge_limit.apply({"enabled": True, "limit": 80}, root=self.root))
        self.assertEqual(charge_limit.apply({"enabled": False, "limit": 80}, root=self.root), "threshold 100")
        self.assertEqual(self.values(), (0, 100))

    def test_s9_plus_levels_go_down_to_fifty(self):
        self.assertEqual(charge_limit.levels()[0], 50)
        self.assertIn(80, charge_limit.levels())


class FastChargeTests(unittest.TestCase):
    def setUp(self):
        device.current(refresh=True)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        params = Path(self.temp.name) / "parameters"
        params.mkdir()
        self.switch = params / "fast_charge"
        self.switch.write_text("Y\n")
        self.state = Path(self.temp.name) / "fast-charge.json"
        patcher = patch.object(fast_charge, "parameter", return_value=self.switch)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_profile_parameter_is_a_module_parameter(self):
        patch.stopall()
        self.assertEqual(str(fast_charge.parameter()),
                         "/sys/module/sm5440_direct/parameters/fast_charge")
        for bad in ("/etc/passwd", "/sys/module/x/parameters/../../y", "/sys/class/power_supply/a"):
            self.assertIsNone(fast_charge.PARAMETER.fullmatch(bad), bad)

    def test_nothing_saved_leaves_the_driver_default(self):
        self.assertIsNone(fast_charge.load(self.state))
        self.assertIsNone(fast_charge.apply(None))
        self.assertTrue(fast_charge.enabled())

    def test_saved_choice_is_applied_once(self):
        fast_charge.save(False, self.state)
        self.assertFalse(fast_charge.load(self.state))
        self.assertEqual(fast_charge.apply(False), "fast charging off")
        self.assertEqual(self.switch.read_text(), "N\n")
        self.assertIsNone(fast_charge.apply(False))
        self.assertEqual(fast_charge.apply(True), "fast charging on")

    def test_running_reads_the_active_report(self):
        self.assertIsNone(fast_charge.running())
        (self.switch.parent / "active").write_text("Y\n")
        self.assertTrue(fast_charge.running())


class BatteryInfoTests(unittest.TestCase):
    def setUp(self):
        device.current(refresh=True)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        write(self.root / "sm5714-battery", capacity=62, status="Charging", technology="Li-ion",
              voltage_now=4012000, voltage_avg=4005000, voltage_ocv=3990000,
              current_now=1850000, current_avg=1800000, temp=312,
              charge_full_design=10090000, voltage_max_design=4400000,
              charge_control_start_threshold=75, charge_control_end_threshold=80)
        write(self.root / "sm5714-usb", online=1, usb_type="Unknown SDP DCP CDP [PD] PD_PPS",
              voltage_max=9000000, current_max=1670000)

    def test_snapshot_in_plain_units(self):
        info = battery_info.read(self.root)
        self.assertEqual((info["level"], info["status"]), (62, "Charging"))
        self.assertAlmostEqual(info["voltage"], 4.012)
        self.assertAlmostEqual(info["current"], 1.85)
        self.assertAlmostEqual(info["power"], 4.012 * 1.85)
        self.assertAlmostEqual(info["temperature"], 31.2)
        self.assertAlmostEqual(info["design_capacity"], 10090)
        self.assertIsNone(info["cycles"], "not reported: left out, never zero")
        self.assertTrue(info["plugged"])
        self.assertEqual(battery_info.adapter_name(info), "USB Power Delivery")
        self.assertAlmostEqual(battery_info.adapter_power(info), 15.03)
        self.assertEqual((info["limit_start"], info["limit_end"]), (75, 80))

    def test_helpers(self):
        self.assertEqual(battery_info.active_choice("auto [inhibit-charge]"), "inhibit-charge")
        self.assertEqual(battery_info.active_choice("PD"), "PD")
        self.assertIsNone(battery_info.active_choice(""))
        self.assertEqual(battery_info.format_duration(3720), "1 h 2 min")
        self.assertEqual(battery_info.format_duration(600), "10 min")
        self.assertEqual(battery_info.format_duration(7200), "2 h")
        self.assertIsNone(battery_info.format_duration(0))
        self.assertIsNone(battery_info.health_percent({"full_capacity": None, "design_capacity": 10090}))
        self.assertEqual(battery_info.health_percent({"full_capacity": 9081, "design_capacity": 10090}), 90)


class SPenInfoTests(unittest.TestCase):
    def test_s9_plus_digitizer_ranges(self):
        # As the S9+'s W90xx reports them: 16714 x 26712, pressure 4095, tilt 63.
        axes = {spen_info.ABS_X: (0, 16714, 107), spen_info.ABS_Y: (0, 26712, 107),
                spen_info.ABS_PRESSURE: (0, 4095, 0),
                spen_info.ABS_TILT_X: (-63, 63, 0), spen_info.ABS_TILT_Y: (-63, 63, 0)}
        described = spen_info.describe(axes)
        self.assertEqual(described["pressure_levels"], 4096)
        self.assertEqual(described["tilt"], 63)
        self.assertEqual(described["grid"], (16715, 26713))
        self.assertEqual(spen_info.describe({}), {"pressure_levels": None, "tilt": None, "grid": None})

    def test_ioctl_number(self):
        # EVIOCGABS(ABS_PRESSURE) from linux/input.h.
        self.assertEqual(spen_info._eviocgabs(spen_info.ABS_PRESSURE), 0x80184558)


if __name__ == "__main__":
    unittest.main()
