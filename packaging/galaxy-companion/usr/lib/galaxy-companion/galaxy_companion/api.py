# SPDX-License-Identifier: MIT
"""The versioned D-Bus interfaces for desktop integrations (docs/dbus-api.md).

galaxy-companion-hardware registers every interface here on its object,
beside its original io.github.agcarbajo.GalaxyCompanion.Hardware.  Each
interface is a small class: its introspection XML, a `values()` that reads
the current state, and a `call()` for its methods.  The service calls
`refresh()` once a second (and after every change it makes), which emits
PropertiesChanged with whatever differs from the last reading.

Nothing here needs root: changes that do (the charge limit, fast charging)
run the existing helper through pkexec, so polkit asks the user exactly as
it does for the Galaxy Companion window.
"""
from gi.repository import Gio, GLib

from . import charge_limit
from . import device
from . import fast_charge
from . import flashlight

PREFIX = "io.github.agcarbajo.GalaxyCompanion."
ERROR = PREFIX + "Error."
API_VERSION = 1
CHARGE_HELPER = "/usr/libexec/galaxy-companion-charge-limit"


class Interface:
    """One D-Bus interface: subclasses set NAME, XML and the two hooks."""

    NAME = ""
    XML = ""

    def __init__(self, emit, signal, hardware):
        self._emit = emit          # emit(interface, changed: dict of Variants)
        self._signal = signal      # signal(interface, name, Variant)
        self._hardware = hardware  # the service's current State, or None
        self._last = {}

    def values(self):
        """{property: (signature, value)} as of now."""
        return {}

    def call(self, method, params, invocation):
        invocation.return_dbus_error(ERROR + "InvalidArgument", f"no method {method}")

    def get(self, name):
        signature, value = self.values()[name]
        return GLib.Variant(signature, value)

    def refresh(self):
        current = self.values()
        changed = {name: GLib.Variant(sig, value) for name, (sig, value) in current.items()
                   if self._last.get(name) != (sig, value)}
        first = not self._last
        self._last = current
        if changed and not first:
            self._emit(self.NAME, changed)

    # -- helpers for subclasses -----------------------------------------------

    def _not_available(self, invocation, what):
        invocation.return_dbus_error(ERROR + "NotAvailable", f"this device has no {what}")

    def _privileged(self, argv, invocation):
        """Runs a root helper through pkexec without blocking the service."""
        try:
            process = Gio.Subprocess.new(
                ["pkexec", *argv],
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE,
            )
        except GLib.Error as error:
            invocation.return_dbus_error(ERROR + "Failed", error.message)
            return

        def done(proc, result):
            try:
                _ok, output, _err = proc.communicate_utf8_finish(result)
            except GLib.Error as error:
                invocation.return_dbus_error(ERROR + "Failed", error.message)
                return
            status = proc.get_exit_status()
            if status == 0:
                invocation.return_value(None)
                self.refresh()
            elif status in (126, 127):
                # pkexec: dismissed, or not authorized.
                invocation.return_dbus_error(ERROR + "NotAuthorized", (output or "").strip()
                                             or "not authorized")
            else:
                invocation.return_dbus_error(ERROR + "Failed", (output or "").strip()
                                             or f"helper exited with {status}")

        process.communicate_utf8_async(None, None, done)


class Device1(Interface):
    NAME = PREFIX + "Device1"
    XML = """
  <interface name="io.github.agcarbajo.GalaxyCompanion.Device1">
    <property name="Model" type="s" access="read"/>
    <property name="Name" type="s" access="read"/>
    <property name="Features" type="as" access="read"/>
    <property name="ApiVersion" type="u" access="read"/>
  </interface>"""

    def values(self):
        profile = device.current()
        return {
            "Model": ("s", profile.model),
            "Name": ("s", profile.name),
            "Features": ("as", sorted(profile.features)),
            "ApiVersion": ("u", API_VERSION),
        }


class Flashlight1(Interface):
    NAME = PREFIX + "Flashlight1"
    XML = """
  <interface name="io.github.agcarbajo.GalaxyCompanion.Flashlight1">
    <property name="Available" type="b" access="read"/>
    <property name="Level" type="u" access="read"/>
    <property name="PreferredLevel" type="u" access="read"/>
    <method name="SetLevel"><arg name="level" type="u" direction="in"/></method>
    <method name="On"/>
    <method name="Off"/>
    <method name="Toggle"/>
  </interface>"""

    def _available(self):
        return device.current().has("flashlight") and flashlight.available()

    def values(self):
        available = self._available()
        return {
            "Available": ("b", available),
            "Level": ("u", flashlight.level() if available else 0),
            "PreferredLevel": ("u", flashlight.stored_level()),
        }

    def call(self, method, params, invocation):
        if not self._available():
            self._not_available(invocation, "flashlight")
            return
        if method == "SetLevel":
            level = params.unpack()[0]
            if level > 255:
                invocation.return_dbus_error(ERROR + "InvalidArgument", "level is 0-255")
                return
            target = level
        elif method == "On":
            target = flashlight.stored_level()
        elif method == "Off":
            target = 0
        elif method == "Toggle":
            target = 0 if flashlight.level() else flashlight.stored_level()
        else:
            super().call(method, params, invocation)
            return
        try:
            flashlight.set_level(target)
        except OSError as error:
            invocation.return_dbus_error(ERROR + "Failed", str(error))
            return
        invocation.return_value(None)
        self.refresh()


class Battery1(Interface):
    NAME = PREFIX + "Battery1"
    XML = """
  <interface name="io.github.agcarbajo.GalaxyCompanion.Battery1">
    <property name="ChargeLimitAvailable" type="b" access="read"/>
    <property name="ChargeLimitEnabled" type="b" access="read"/>
    <property name="ChargeLimit" type="u" access="read"/>
    <property name="ChargeLimitLevels" type="au" access="read"/>
    <property name="FastChargeAvailable" type="b" access="read"/>
    <property name="FastCharge" type="b" access="read"/>
    <method name="SetChargeLimit"><arg name="enabled" type="b" direction="in"/><arg name="level" type="u" direction="in"/></method>
    <method name="SetFastCharge"><arg name="enabled" type="b" direction="in"/></method>
  </interface>"""

    def values(self):
        limit_available = charge_limit.available()
        state = charge_limit.load() if limit_available else {"enabled": False, "limit": 0}
        fast_available = fast_charge.available()
        return {
            "ChargeLimitAvailable": ("b", limit_available),
            "ChargeLimitEnabled": ("b", bool(state.get("enabled"))),
            "ChargeLimit": ("u", int(state.get("limit") or 0)),
            "ChargeLimitLevels": ("au", list(charge_limit.levels()) if limit_available else []),
            "FastChargeAvailable": ("b", fast_available),
            "FastCharge": ("b", bool(fast_charge.enabled()) if fast_available else False),
        }

    def call(self, method, params, invocation):
        if method == "SetChargeLimit":
            if not charge_limit.available():
                self._not_available(invocation, "charge limit")
                return
            enabled, level = params.unpack()
            if level not in charge_limit.levels():
                invocation.return_dbus_error(
                    ERROR + "InvalidArgument",
                    "level must be one of " + ", ".join(map(str, charge_limit.levels())))
                return
            self._privileged([CHARGE_HELPER, "set", "on" if enabled else "off", str(level)], invocation)
        elif method == "SetFastCharge":
            if not fast_charge.available():
                self._not_available(invocation, "fast-charge switch")
                return
            enabled = params.unpack()[0]
            self._privileged([CHARGE_HELPER, "fast-charge", "on" if enabled else "off"], invocation)
        else:
            super().call(method, params, invocation)


class Pen1(Interface):
    """The S Pen: silo, charge and the Bluetooth remote's buttons.

    `TipDirection` is the way the pen's tip points in its silo relative to
    the panel's natural orientation (`left`, `right`); turning that into a
    screen edge depends on the desktop's rotation, so integrations do it.
    """

    NAME = PREFIX + "Pen1"
    XML = """
  <interface name="io.github.agcarbajo.GalaxyCompanion.Pen1">
    <property name="Available" type="b" access="read"/>
    <property name="State" type="s" access="read"/>
    <property name="Docked" type="b" access="read"/>
    <property name="TipDirection" type="s" access="read"/>
    <property name="Battery" type="i" access="read"/>
    <property name="Charging" type="b" access="read"/>
    <property name="RemoteConnected" type="b" access="read"/>
    <signal name="DockChanged"><arg name="docked" type="b"/><arg name="tip_direction" type="s"/></signal>
    <signal name="Button"><arg name="gesture" type="s"/></signal>
  </interface>"""

    def values(self):
        state = self._hardware() if self._hardware else None
        if state is None or not device.current().has("spen"):
            return {"Available": ("b", False), "State": ("s", "unavailable"), "Docked": ("b", False),
                    "TipDirection": ("s", ""), "Battery": ("i", -1), "Charging": ("b", False),
                    "RemoteConnected": ("b", False)}
        tip = {"tip-left": "left", "tip-right": "right"}.get(state.PenOrientation, "")
        return {
            "Available": ("b", state.PenState != "unavailable"),
            "State": ("s", state.PenState),
            "Docked": ("b", state.PenState == "docked"),
            "TipDirection": ("s", tip),
            "Battery": ("i", state.PenBattery),
            "Charging": ("b", state.PenCharging),
            "RemoteConnected": ("b", state.PenBluetoothConnected),
        }

    def refresh(self):
        before = self._last.get("Docked")
        super().refresh()
        after = self._last.get("Docked")
        if before is not None and after != before:
            self._signal(self.NAME, "DockChanged", GLib.Variant(
                "(bs)", (after[1], self._last["TipDirection"][1])))

    def button(self, gesture):
        self._signal(self.NAME, "Button", GLib.Variant("(s)", (gesture,)))


INTERFACES = (Device1, Flashlight1, Battery1, Pen1)


class Api:
    """Every versioned interface, registered on one object."""

    def __init__(self, hardware=None):
        """hardware: a callable returning the service's current State."""
        self.hardware = hardware
        self.connection = None
        self.path = None
        self.interfaces = {}
        self.registrations = []

    def _emit(self, name, changed):
        if self.connection is None:
            return
        self.connection.emit_signal(
            None, self.path, "org.freedesktop.DBus.Properties", "PropertiesChanged",
            GLib.Variant("(sa{sv}as)", (name, changed, [])),
        )

    def _signal(self, name, member, value):
        if self.connection is not None:
            self.connection.emit_signal(None, self.path, name, member, value)

    def pen_button(self, gesture):
        pen = self.interfaces.get(Pen1.NAME)
        if pen is not None:
            pen.button(gesture)

    def register(self, connection, path):
        self.connection, self.path = connection, path
        node = Gio.DBusNodeInfo.new_for_xml(
            "<node>" + "".join(cls.XML for cls in INTERFACES) + "</node>")
        for cls, info in zip(INTERFACES, node.interfaces):
            interface = cls(self._emit, self._signal, self.hardware)
            self.interfaces[cls.NAME] = interface
            self.registrations.append(connection.register_object(
                path, info,
                lambda _c, _s, _p, _i, method, params, invocation, it=interface:
                    it.call(method, params, invocation),
                lambda _c, _s, _p, _i, name, it=interface: it.get(name),
                None,
            ))
            interface.refresh()

    def refresh(self):
        for interface in self.interfaces.values():
            try:
                interface.refresh()
            except Exception as error:  # noqa: BLE001 - one interface must not stop the rest
                print(f"galaxy-companion-hardware: {interface.NAME}: {error}", flush=True)

    def close(self):
        if self.connection is not None:
            for registration in self.registrations:
                self.connection.unregister_object(registration)
        self.registrations = []
