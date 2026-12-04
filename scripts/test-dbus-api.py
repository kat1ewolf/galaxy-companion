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
        cls.bus = Gio.TestDBus.new(Gio.TestDBusFlags.NONE)
        cls.bus.up()
        os.environ["DBUS_SESSION_BUS_ADDRESS"] = cls.bus.get_bus_address()
        from galaxy_companion import api
        cls.api_module = api
        flags = (Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
                 | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION)
        cls.server = Gio.DBusConnection.new_for_address_sync(cls.bus.get_bus_address(), flags, None, None)
        from types import SimpleNamespace
        cls.state = SimpleNamespace(PenState="unpaired", PenOrientation="unknown", PenBattery=-1,
                                    PenCharging=False, PenBluetoothConnected=False)
        cls.api = api.Api(lambda: cls.state)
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


if __name__ == "__main__":
    unittest.main()
