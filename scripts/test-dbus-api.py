#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The versioned D-Bus API (docs/dbus-api.md) on a private bus, with a fake LED."""
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/galaxy-companion/usr/lib/galaxy-companion"))

import gi  # noqa: E402
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

PATH = "/io/github/agcarbajo/GalaxyCompanion/Hardware"
NAME = "io.github.agcarbajo.GalaxyCompanion.Hardware"
P = "io.github.agcarbajo.GalaxyCompanion."


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        led = Path(cls.temp.name) / "white:flash"
        led.mkdir()
        (led / "brightness").write_text("0\n")
        (led / "max_brightness").write_text("255\n")
        cls.led = led
        os.environ["GALAXY_COMPANION_LEDS"] = cls.temp.name
        os.environ["GALAXY_COMPANION_DEVICE"] = "gts9pwifi"
        os.environ["GSETTINGS_BACKEND"] = "memory"
        display = {key: os.environ[key] for key in ("DISPLAY", "WAYLAND_DISPLAY") if key in os.environ}
        cls.bus = Gio.TestDBus.new(Gio.TestDBusFlags.NONE)
        cls.bus.up()
        os.environ.update(display)    # up() unsets them; the page test wants GTK
        os.environ["DBUS_SESSION_BUS_ADDRESS"] = cls.bus.get_bus_address()
        from galaxy_companion import api
        cls.api_module = api
        flags = (Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
                 | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION)
        cls.server = Gio.DBusConnection.new_for_address_sync(cls.bus.get_bus_address(), flags, None, None)
        from types import SimpleNamespace
        cls.state = SimpleNamespace(PenState="unpaired", PenOrientation="unknown", PenBattery=-1,
                                    PenCharging=False, PenBluetoothConnected=False)
        cls.pulses = []
        motor = SimpleNamespace(available=True,
                                vibrate=lambda duration, magnitude: cls.pulses.append((duration, magnitude)) or True)
        cls.api = api.Api(lambda: cls.state, lambda: motor)
        cls.api.register(cls.server, PATH)
        cls.owner = Gio.bus_own_name_on_connection(cls.server, NAME, Gio.BusNameOwnerFlags.NONE, None, None)
        cls.client = Gio.DBusConnection.new_for_address_sync(
            cls.bus.get_bus_address(),
            Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
            None, None)

    @classmethod
    def tearDownClass(cls):
        cls.api.close()
        Gio.bus_unown_name(cls.owner)
        cls.client.close_sync(None)
        cls.server.close_sync(None)
        cls.bus.down()
        cls.temp.cleanup()

    def call(self, interface, method, args=None, reply=None):
        result = []
        error = []

        def done(conn, res):
            try:
                result.append(conn.call_finish(res))
            except GLib.Error as e:
                error.append(e)

        self.client.call(NAME, PATH, P + interface, method, args,
                         GLib.VariantType(reply) if reply else None,
                         Gio.DBusCallFlags.NONE, 5000, None, done)
        context = GLib.MainContext.default()
        while not result and not error:
            context.iteration(True)
        if error:
            raise error[0]
        return result[0].unpack()

    def prop(self, interface, name):
        return self.call_props("Get", GLib.Variant("(ss)", (P + interface, name)))[0]

    def call_props(self, method, args):
        result = []

        def done(conn, res):
            result.append(conn.call_finish(res))

        self.client.call(NAME, PATH, "org.freedesktop.DBus.Properties", method, args,
                         None, Gio.DBusCallFlags.NONE, 5000, None, done)
        while not result:
            GLib.MainContext.default().iteration(True)
        return result[0].unpack()

    def test_device(self):
        self.assertEqual(self.prop("Device1", "Model"), "SM-X810")
        self.assertEqual(self.prop("Device1", "ApiVersion"), 1)
        self.assertIn("flashlight", self.prop("Device1", "Features"))

    def test_flashlight(self):
        self.assertTrue(self.prop("Flashlight1", "Available"))
        self.call("Flashlight1", "SetLevel", GLib.Variant("(u)", (40,)))
        self.assertEqual((self.led / "brightness").read_text().strip(), "40")
        self.assertEqual(self.prop("Flashlight1", "Level"), 40)
        self.call("Flashlight1", "Toggle")
        self.assertEqual(self.prop("Flashlight1", "Level"), 0)
        self.call("Flashlight1", "On")
        self.assertEqual(self.prop("Flashlight1", "Level"), 40, "On uses the preferred level")
        self.call("Flashlight1", "Off")
        with self.assertRaises(GLib.Error) as raised:
            self.call("Flashlight1", "SetLevel", GLib.Variant("(u)", (300,)))
        self.assertIn("InvalidArgument", raised.exception.message)

    def wait(self, condition, seconds=2):
        deadline = GLib.get_monotonic_time() + seconds * 1_000_000
        while not condition() and GLib.get_monotonic_time() < deadline:
            GLib.MainContext.default().iteration(False)
        return condition()

    def test_app_client(self):
        """The window's ApiInterface: cached values, change notices, errors."""
        from galaxy_companion.hardware import ApiInterface
        flash = ApiInterface("Flashlight1", self.client)
        self.assertTrue(flash.connected)
        changes = []
        flash.connect("changed", lambda *_a: changes.append(flash.get("Level")))
        replies = []
        flash.call("SetLevel", GLib.Variant("(u)", (33,)), replies.append)
        self.assertTrue(self.wait(lambda: replies and 33 in changes), (replies, changes))
        self.assertEqual(replies, [None])
        flash.call("SetLevel", GLib.Variant("(u)", (999,)), replies.append)
        self.assertTrue(self.wait(lambda: len(replies) == 2))
        self.assertIn("level is 0-255", replies[1])
        flash.call("Off")
        self.assertTrue(self.wait(lambda: flash.get("Level") == 0))
        absent = ApiInterface("Flashlight1", self.client)
        absent.proxy = None
        self.assertFalse(absent.connected)
        self.assertEqual(absent.get("Level", 7), 7)
        absent.call("Off", None, replies.append)
        self.assertIn("not running", replies[-1])

    def test_flashlight_page_follows_the_service(self):
        """The window's page changes the LED through Flashlight1 and shows
        changes made by anyone else."""
        try:
            gi.require_version("Adw", "1")
            from gi.repository import Adw
            gi.require_version("Gtk", "4.0")
            from gi.repository import Gtk
            if not Gtk.init_check():
                raise ImportError
            Adw.init()
        except (ImportError, ValueError):
            self.skipTest("no display for GTK")
        from galaxy_companion.flashlight_page import FlashlightPage
        from galaxy_companion.hardware import ApiInterface
        page = FlashlightPage(ApiInterface("Flashlight1", self.client))
        self.assertFalse(page.switch.get_active())
        page.scale.set_value(50)
        page.switch.set_active(True)
        self.assertTrue(self.wait(lambda: (self.led / "brightness").read_text().strip() == "50"))
        self.call("Flashlight1", "Off")          # a tile, say
        self.assertTrue(self.wait(lambda: not page.switch.get_active()))
        page._local_change = 0
        self.call("Flashlight1", "SetLevel", GLib.Variant("(u)", (120,)))
        self.assertTrue(self.wait(lambda: page.switch.get_active() and page.scale.get_value() == 120))
        self.call("Flashlight1", "Off")

    def test_window_client_reads_the_pen_from_pen1(self):
        """The window's HardwareClient: the S Pen from Pen1, vibration
        through Haptics1 (the original interface no longer has either)."""
        from galaxy_companion.hardware import HardwareClient
        client = HardwareClient()
        self.state.PenState, self.state.PenOrientation = "docked", "tip-right"
        self.state.PenBattery, self.state.PenCharging = 64, True
        self.api.refresh()
        self.assertTrue(self.wait(lambda: client.state.pen_state == "docked"), client.state)
        self.assertEqual(client.state.pen_orientation, "tip-right")
        self.assertEqual(client.state.pen_battery, 64)
        self.assertTrue(client.state.pen_charging)
        self.assertTrue(self.wait(lambda: client.haptics is not None))
        before = len(self.pulses)
        client.vibrate(30, 40000)
        self.assertTrue(self.wait(lambda: len(self.pulses) > before))
        self.assertEqual(self.pulses[-1], (30, 40000))
        self.state.PenState, self.state.PenOrientation = "unpaired", "unknown"
        self.state.PenBattery, self.state.PenCharging = -1, False
        self.api.refresh()

    def test_changes_are_signalled(self):
        seen = []
        sub = self.client.signal_subscribe(
            NAME, "org.freedesktop.DBus.Properties", "PropertiesChanged", PATH, None,
            Gio.DBusSignalFlags.NONE,
            lambda *a: seen.append(a[5].unpack()), )
        try:
            self.call("Flashlight1", "SetLevel", GLib.Variant("(u)", (10,)))
            deadline = GLib.get_monotonic_time() + 2_000_000
            while not seen and GLib.get_monotonic_time() < deadline:
                GLib.MainContext.default().iteration(False)
            self.assertTrue(any(iface == P + "Flashlight1" and changed.get("Level") == 10
                                for iface, changed, _ in seen), seen)
        finally:
            self.client.signal_unsubscribe(sub)
            self.call("Flashlight1", "Off")

    def test_battery_shape(self):
        values = self.call_props("GetAll", GLib.Variant("(s)", (P + "Battery1",)))[0]
        for key in ("ChargeLimitAvailable", "ChargeLimitEnabled", "ChargeLimit",
                    "ChargeLimitLevels", "FastChargeAvailable", "FastCharge"):
            self.assertIn(key, values)
        if not values["ChargeLimitAvailable"]:
            with self.assertRaises(GLib.Error) as raised:
                self.call("Battery1", "SetChargeLimit", GLib.Variant("(bu)", (True, 80)))
            self.assertIn("NotAvailable", raised.exception.message)


    def wait_for(self, seen, check):
        deadline = GLib.get_monotonic_time() + 2_000_000
        while not check() and GLib.get_monotonic_time() < deadline:
            GLib.MainContext.default().iteration(False)

    def test_pen(self):
        signals = []
        sub = self.client.signal_subscribe(
            NAME, P + "Pen1", None, PATH, None, Gio.DBusSignalFlags.NONE,
            lambda c, sender, path, iface, member, params: signals.append((member, params.unpack())))
        try:
            self.assertFalse(self.prop("Pen1", "Docked"))
            self.state.PenState, self.state.PenOrientation = "docked", "tip-left"
            self.state.PenBattery, self.state.PenCharging = 77, True
            self.api.refresh()
            self.wait_for(signals, lambda: signals)
            self.assertIn(("DockChanged", (True, "left")), signals)
            self.assertEqual(self.prop("Pen1", "TipDirection"), "left")
            self.assertEqual(self.prop("Pen1", "Battery"), 77)
            self.api.pen_button("double-press")
            self.wait_for(signals, lambda: any(m == "Button" for m, _ in signals))
            self.assertIn(("Button", ("double-press",)), signals)
        finally:
            self.client.signal_unsubscribe(sub)
            self.state.PenState, self.state.PenOrientation = "unpaired", "unknown"
            self.api.refresh()


    def test_fingerprint_target(self):
        fp = self.api.interfaces[P + "FingerprintTarget1"]
        run = Path(self.temp.name) / "fp-run"
        run.mkdir(exist_ok=True)
        hbm = Path(self.temp.name) / "fod_mode"
        hbm.write_text("0\n")
        fp.RUN = str(run)
        fp.config = dict(fp.config, hbm=str(hbm))
        fp._pulse = lambda available: None      # no root broker on this bus
        fp.FALLBACK = "/nonexistent"
        self.assertEqual(self.prop("FingerprintTarget1", "SensorRect"), (798, 2583, 156, 155))
        self.assertFalse(self.prop("FingerprintTarget1", "Active"))

        signals = []
        sub = self.client.signal_subscribe(
            NAME, P + "FingerprintTarget1", None, PATH, None, Gio.DBusSignalFlags.NONE,
            lambda c, sender, path, iface, member, params: signals.append((member, params.unpack())))
        try:
            with self.assertRaises(GLib.Error) as raised:
                self.call("FingerprintTarget1", "SetTargetVisible", GLib.Variant("(b)", (True,)))
            self.assertIn("NotAuthorized", raised.exception.message)
            self.call("FingerprintTarget1", "ClaimTarget", GLib.Variant("(s)", ("test",)))
            self.assertEqual(self.prop("FingerprintTarget1", "Owner"), "test")

            # Another connection cannot take it.
            other = Gio.DBusConnection.new_for_address_sync(
                self.bus.get_bus_address(),
                Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
                None, None)
            done = []
            other.call(NAME, PATH, P + "FingerprintTarget1", "ClaimTarget", GLib.Variant("(s)", ("x",)),
                       None, Gio.DBusCallFlags.NONE, 5000, None,
                       lambda c, r: done.append(self._result(c, r)))
            self.wait_for(done, lambda: done)
            self.assertIn("Busy", done[0])
            other.close_sync(None)

            import time
            now = time.monotonic_ns() // 1000
            (run / "active").write_text(f"active {now + 2_000_000}\n")
            (run / "light").write_text(f"prepare {now}\n")
            fp.refresh()
            self.wait_for(signals, lambda: any(m == "LightRequested" for m, _ in signals))
            self.assertIn(("LightRequested", (now,)), signals)
            self.assertTrue(self.prop("FingerprintTarget1", "Active"))
            hbm.write_text("1\n")
            fp.refresh()
            self.assertTrue(self.prop("FingerprintTarget1", "Illuminated"))

            self.call("FingerprintTarget1", "ReleaseTarget")
            self.assertEqual(self.prop("FingerprintTarget1", "Owner"), "")
        finally:
            self.client.signal_unsubscribe(sub)
            for name in ("active", "light"):
                (run / name).unlink(missing_ok=True)
            hbm.write_text("0\n")
            fp.refresh()

    def test_dual_boot_shape(self):
        values = self.call_props("GetAll", GLib.Variant("(s)", (P + "DualBoot1",)))[0]
        for key in ("Available", "Systems", "Running", "Next", "RebootModes"):
            self.assertIn(key, values)
        if not values["Available"]:
            with self.assertRaises(GLib.Error) as raised:
                self.call("DualBoot1", "SwitchTo", GLib.Variant("(sb)", ("android", False)))
            self.assertIn("NotAvailable", raised.exception.message)
        with self.assertRaises(GLib.Error) as raised:
            self.call("DualBoot1", "RebootInto", GLib.Variant("(s)", ("fastboot",)))
        self.assertIn("InvalidArgument", raised.exception.message)

    def test_haptics(self):
        self.assertTrue(self.prop("Haptics1", "Available"))
        self.call("Haptics1", "Vibrate", GLib.Variant("(uu)", (30, 40000)))
        self.call("Haptics1", "KeyPress")
        self.assertEqual(self.pulses[0], (30, 40000))
        self.assertIn(self.pulses[1][0], (24, 42, 66))
        with self.assertRaises(GLib.Error) as raised:
            self.call("Haptics1", "Vibrate", GLib.Variant("(uu)", (5000, 1)))
        self.assertIn("InvalidArgument", raised.exception.message)

    def test_fallback_backs_off(self):
        fp = self.api.interfaces[P + "FingerprintTarget1"]
        started = []
        fp.FALLBACK = "/bin/true"
        saved = Gio.Subprocess.new
        try:
            Gio.Subprocess.new = lambda argv, flags: started.append(argv) or saved(["/bin/true"], flags)
            fp.fallback, fp.fallback_started = None, 0
            fp._start_fallback()
            fp.fallback = None          # it exited at once
            fp._start_fallback()
            self.assertEqual(len(started), 1, "no relaunch within the retry interval")
        finally:
            Gio.Subprocess.new = saved
            fp.FALLBACK = "/nonexistent"

    @staticmethod
    def _result(conn, res):
        try:
            conn.call_finish(res)
            return "ok"
        except GLib.Error as error:
            return error.message


if __name__ == "__main__":
    unittest.main()
