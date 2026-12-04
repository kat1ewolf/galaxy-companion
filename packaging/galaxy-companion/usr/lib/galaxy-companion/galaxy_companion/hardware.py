# SPDX-License-Identifier: MIT
"""D-Bus-only hardware boundary used by the preferences UI."""

from dataclasses import dataclass

from gi.repository import Gio, GLib, GObject


BUS_NAME = "io.github.agcarbajo.GalaxyCompanion.Hardware"
OBJECT_PATH = "/io/github/agcarbajo/GalaxyCompanion/Hardware"
INTERFACE = BUS_NAME


@dataclass(frozen=True)
class HardwareState:
    pen_state: str = "unavailable"
    pen_orientation: str = "unknown"
    pen_battery: int = -1
    pen_charging: bool = False
    keyboard_present: bool = False
    keyboard_model: str = ""
    keyboard_name: str = ""
    remapping_available: bool = False
    last_special_key: str = ""
    button_actions_available: bool = False
    bluetooth_available: bool = False
    pen_bluetooth_paired: bool = False
    pen_bluetooth_connected: bool = False
    pen_pairing_active: bool = False
    gesture_available: bool = False
    haptics_available: bool = False


class HardwareClient(GObject.Object):
    """Small async client; no sysfs or input path is allowed above this layer.

    The S Pen comes from the public Pen1 interface and vibration goes through
    Haptics1 (docs/dbus-api.md); the rest from the service's original,
    private interface, which only this window uses.
    """

    __gsignals__ = {"state-changed": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self):
        super().__init__()
        self.state = HardwareState()
        self.proxy = None
        self.pen = None
        self.haptics = None
        for name, attribute in (("Pen1", "pen"), ("Haptics1", "haptics")):
            Gio.DBusProxy.new_for_bus(
                Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, None, BUS_NAME, OBJECT_PATH,
                API_PREFIX + name, None, self._api_ready, attribute)
        Gio.DBusProxy.new_for_bus(
            Gio.BusType.SESSION,
            Gio.DBusProxyFlags.NONE,
            None,
            BUS_NAME,
            OBJECT_PATH,
            INTERFACE,
            None,
            self._proxy_ready,
        )

    def _proxy_ready(self, _source, result):
        try:
            self.proxy = Gio.DBusProxy.new_for_bus_finish(result)
        except GLib.Error:
            return
        self.proxy.connect("g-properties-changed", self._properties_changed)
        self._read_properties()

    def _api_ready(self, _source, result, attribute):
        try:
            proxy = Gio.DBusProxy.new_for_bus_finish(result)
        except GLib.Error:
            return
        setattr(self, attribute, proxy)
        if attribute == "pen":
            proxy.connect("g-properties-changed", self._properties_changed)
            self._read_properties()

    def _properties_changed(self, *_args):
        self._read_properties()

    @staticmethod
    def _cached(proxy, name, fallback):
        value = proxy.get_cached_property(name) if proxy is not None else None
        return value.unpack() if value is not None else fallback

    def _value(self, name, fallback):
        return self._cached(self.proxy, name, fallback)

    def _pen(self, name, fallback):
        return self._cached(self.pen, name, fallback)

    def _read_properties(self):
        tip = self._pen("TipDirection", "")
        self.state = HardwareState(
            pen_state=self._pen("State", "unavailable"),
            pen_orientation=f"tip-{tip}" if tip else "unknown",
            pen_battery=self._pen("Battery", -1),
            pen_charging=self._pen("Charging", False),
            keyboard_present=self._value("KeyboardPresent", False),
            keyboard_model=self._value("KeyboardModel", ""),
            keyboard_name=self._value("KeyboardName", ""),
            remapping_available=self._value("RemappingAvailable", False),
            last_special_key=self._value("LastSpecialKey", ""),
            button_actions_available=self._value("ButtonActionsAvailable", False),
            bluetooth_available=self._value("BluetoothAvailable", False),
            pen_bluetooth_paired=self._value("PenBluetoothPaired", False),
            pen_bluetooth_connected=self._pen("RemoteConnected", False),
            pen_pairing_active=self._value("PenPairingActive", False),
            gesture_available=self._value("GestureAvailable", False),
            haptics_available=self._value("HapticsAvailable", False),
        )
        self.emit("state-changed")

    def vibrate(self, duration_ms=80, magnitude=65535):
        if self.haptics is None:
            return
        self.haptics.call(
            "Vibrate",
            GLib.Variant("(uu)", (duration_ms, magnitude)),
            Gio.DBusCallFlags.NONE,
            2000,
            None,
            None,
        )


API_PREFIX = "io.github.agcarbajo.GalaxyCompanion."


class ApiInterface(GObject.Object):
    """One versioned interface of the service (docs/dbus-api.md).

    `changed` fires when the service announces new property values.
    `connected` is False while the service is not running: the pages then
    read and change the hardware through their own modules, as before.
    """

    __gsignals__ = {"changed": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self, name, connection=None):
        super().__init__()
        self.name = API_PREFIX + name
        try:
            connection = connection or Gio.bus_get_sync(Gio.BusType.SESSION, None)
            self.proxy = Gio.DBusProxy.new_sync(
                connection, Gio.DBusProxyFlags.DO_NOT_AUTO_START, None,
                BUS_NAME, OBJECT_PATH, self.name, None)
        except GLib.Error:
            self.proxy = None
            return
        self.proxy.connect("g-properties-changed", lambda *_args: self.emit("changed"))
        self.proxy.connect("notify::g-name-owner", lambda *_args: self.emit("changed"))

    @property
    def connected(self):
        return self.proxy is not None and self.proxy.get_name_owner() is not None

    def get(self, name, default=None):
        if not self.connected:
            return default
        value = self.proxy.get_cached_property(name)
        return value.unpack() if value is not None else default

    def call(self, method, args=None, done=None, timeout_ms=120_000):
        """Calls `method`; done(error message or None) when it returns.

        The long default timeout leaves room for a polkit password prompt.
        """
        if not self.connected:
            if done:
                done("the Galaxy Companion service is not running")
            return

        def finished(proxy, result):
            try:
                proxy.call_finish(result)
                error = None
            except GLib.Error as failure:
                Gio.DBusError.strip_remote_error(failure)
                error = failure.message
            if done:
                done(error)

        self.proxy.call(method, args, Gio.DBusCallFlags.NONE, timeout_ms, None, finished)
