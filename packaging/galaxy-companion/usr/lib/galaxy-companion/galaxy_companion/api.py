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
import os
import time

from gi.repository import Gio, GLib

import json

from . import boot_sets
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

    def set_property(self, name, value):
        return False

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


class FingerprintTarget1(Interface):
    """The under-display reader's target, for any desktop.

    Underneath stays the protocol the GNOME overlay already speaks: the EL721
    driver (fprintd, root) writes `active`, `light` and `last-release` in its
    runtime directory and raises the panel's global high brightness only after
    the root broker (io.github.agcarbajo.Gts9uFingerprintUI, system bus) has
    been told the darkening frame is on screen.  The broker accepts one client
    at a time and only the active session's user, so this service talks to it
    only for an integration that claimed the target here (the fallback
    overlay, or another desktop's); GNOME's own overlay talks to it directly
    and just claims the target so that nothing else draws.
    """

    NAME = PREFIX + "FingerprintTarget1"
    XML = """
  <interface name="io.github.agcarbajo.GalaxyCompanion.FingerprintTarget1">
    <property name="Available" type="b" access="read"/>
    <property name="SensorRect" type="(iiii)" access="read"/>
    <property name="Active" type="b" access="read"/>
    <property name="Illuminated" type="b" access="read"/>
    <property name="Owner" type="s" access="read"/>
    <property name="FallbackEnabled" type="b" access="readwrite"/>
    <method name="ClaimTarget"><arg name="integration" type="s" direction="in"/></method>
    <method name="ReleaseTarget"/>
    <method name="SetTargetVisible"><arg name="visible" type="b" direction="in"/></method>
    <method name="Presented"><arg name="token" type="t" direction="in"/></method>
    <signal name="LightRequested"><arg name="token" type="t"/></signal>
    <signal name="LightReleased"/>
  </interface>"""

    RUN = "/run/gts9u-fingerprint"
    BROKER = "io.github.agcarbajo.Gts9uFingerprintUI"
    BROKER_PATH = "/io/github/agcarbajo/Gts9uFingerprintUI"
    FALLBACK = "/usr/libexec/galaxy-companion-fingerprint-overlay"
    SETTINGS_KEY = "fingerprint-target-fallback"
    POLL_MS = 40
    PULSE_US = 500_000

    def __init__(self, *args):
        super().__init__(*args)
        self.owner = ""            # integration name
        self.owner_sender = None   # its unique bus name
        self.owner_watch = 0
        self.visible = False
        self.last_pulse = 0
        self.light_token = 0
        self.release_token = 0
        self.poll_id = 0
        self.fallback = None
        self.fallback_started = 0
        self.connection = None
        profile = device.current()
        self.config = getattr(profile, "fingerprint", None) or {}
        self.settings = None
        source = Gio.SettingsSchemaSource.get_default()
        schema = source.lookup("io.github.agcarbajo.GalaxyCompanion", True) if source else None
        if schema is not None and schema.has_key(self.SETTINGS_KEY):
            self.settings = Gio.Settings.new("io.github.agcarbajo.GalaxyCompanion")

    # -- reading the driver's state ---------------------------------------------

    def _available(self):
        return device.current().has("fingerprint")

    @staticmethod
    def _now_us():
        return time.monotonic_ns() // 1000

    def _read(self, name):
        try:
            with open(os.path.join(self.RUN, name), encoding="ascii") as handle:
                return handle.read()
        except (OSError, UnicodeError):
            return ""

    @staticmethod
    def _token(text, word, now):
        parts = text.split()
        if len(parts) != 2 or parts[0] != word or not parts[1].isdigit():
            return 0
        token = int(parts[1])
        return token if 0 < token <= now and now - token < 1_000_000 else 0

    def _hbm(self):
        path = self.config.get("hbm", "/sys/class/backlight/ae94000.dsi.0/fod_mode")
        try:
            with open(path, encoding="ascii") as handle:
                return handle.read().strip() not in ("", "0")
        except OSError:
            return False

    def _active(self, now, hbm):
        parts = self._read("active").split()
        if len(parts) == 2 and parts[0] == "active" and parts[1].isdigit():
            expires = int(parts[1])
            if now < expires <= now + 3_000_000:
                return True
        return hbm

    def _fallback_enabled(self):
        return self.settings.get_boolean(self.SETTINGS_KEY) if self.settings else True

    def values(self):
        rect = tuple(self.config.get("sensor_rect", (0, 0, 0, 0)))
        if not self._available():
            return {"Available": ("b", False), "SensorRect": ("(iiii)", (0, 0, 0, 0)),
                    "Active": ("b", False), "Illuminated": ("b", False),
                    "Owner": ("s", self.owner), "FallbackEnabled": ("b", self._fallback_enabled())}
        now = self._now_us()
        hbm = self._hbm()
        return {
            "Available": ("b", True),
            "SensorRect": ("(iiii)", rect),
            "Active": ("b", self._active(now, hbm)),
            "Illuminated": ("b", hbm),
            "Owner": ("s", self.owner),
            "FallbackEnabled": ("b", self._fallback_enabled()),
        }

    def refresh(self):
        # Fast polling only while fprintd has its runtime directory: that is
        # when a capture can happen, and the handshake has a one-second limit.
        if self._available() and os.path.isdir(self.RUN):
            if not self.poll_id:
                self.poll_id = GLib.timeout_add(self.POLL_MS, self._poll)
        self._tick()

    def _poll(self):
        if not os.path.isdir(self.RUN):
            self.poll_id = 0
            self._tick()
            return GLib.SOURCE_REMOVE
        self._tick()
        return GLib.SOURCE_CONTINUE

    def _tick(self):
        super().refresh()
        if not self._available():
            return
        now = self._now_us()
        token = self._token(self._read("light"), "prepare", now)
        if token and token != self.light_token:
            self.light_token = token
            self._signal(self.NAME, "LightRequested", GLib.Variant("(t)", (token,)))
        release = self._token(self._read("last-release"), "release", now)
        if release and release != self.release_token:
            self.release_token = release
            self._signal(self.NAME, "LightReleased", None)
        if self.owner and self.visible and now - self.last_pulse >= self.PULSE_US:
            self._pulse(True)
        active = self._last.get("Active", ("b", False))[1]
        if active and not self.owner and self._fallback_enabled():
            self._start_fallback()

    # -- the root broker --------------------------------------------------------

    def _session_id(self):
        """The user's graphical session: the one the broker accepts."""
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        reply = bus.call_sync("org.freedesktop.login1", "/org/freedesktop/login1",
                              "org.freedesktop.login1.Manager", "GetUser",
                              GLib.Variant("(u)", (os.getuid(),)), None,
                              Gio.DBusCallFlags.NONE, 1000, None)
        user_path = reply.unpack()[0]
        display = bus.call_sync("org.freedesktop.login1", user_path,
                                "org.freedesktop.DBus.Properties", "Get",
                                GLib.Variant("(ss)", ("org.freedesktop.login1.User", "Display")),
                                None, Gio.DBusCallFlags.NONE, 1000, None)
        return display.unpack()[0][0]

    def _broker(self, method, args, invocation=None):
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
            session = self._session_id()
        except GLib.Error as error:
            if invocation:
                invocation.return_dbus_error(ERROR + "Failed", error.message)
            return

        def done(conn, result):
            try:
                conn.call_finish(result)
                if invocation:
                    invocation.return_value(None)
            except GLib.Error as error:
                if invocation:
                    invocation.return_dbus_error(ERROR + "Failed", error.message)

        bus.call(self.BROKER, self.BROKER_PATH, self.BROKER, method,
                 GLib.Variant("(s" + args[0] + ")", (session, args[1])), None,
                 Gio.DBusCallFlags.NONE, 1000, None, done)

    def _pulse(self, available):
        self.last_pulse = self._now_us()
        self._broker("Pulse", ("b", available))

    # -- integrations -----------------------------------------------------------

    def _vanished(self, *_args):
        self._release()

    def _release(self):
        if self.owner_watch:
            Gio.bus_unwatch_name(self.owner_watch)
            self.owner_watch = 0
        if self.visible:
            self.visible = False
            self._pulse(False)
        self.owner, self.owner_sender = "", None
        super().refresh()

    RETRY_US = 10_000_000

    def _start_fallback(self):
        # An overlay that cannot draw here (GNOME has no layer-shell, or no
        # Wayland session) exits at once; try again only now and then.
        now = self._now_us()
        if (self.fallback is not None or not os.access(self.FALLBACK, os.X_OK)
                or now - self.fallback_started < self.RETRY_US):
            return
        self.fallback_started = now
        try:
            self.fallback = Gio.Subprocess.new([self.FALLBACK], Gio.SubprocessFlags.NONE)
        except GLib.Error as error:
            print(f"galaxy-companion-hardware: fingerprint fallback: {error.message}", flush=True)
            return
        self.fallback.wait_async(None, lambda *_a: setattr(self, "fallback", None))

    def call(self, method, params, invocation):
        sender = invocation.get_sender()
        if not self._available():
            self._not_available(invocation, "under-display fingerprint reader")
            return
        if method == "ClaimTarget":
            integration = params.unpack()[0].strip() or "unnamed"
            if self.owner and self.owner_sender != sender:
                invocation.return_dbus_error(ERROR + "Busy", f"{self.owner} draws the target")
                return
            self.owner, self.owner_sender = integration, sender
            if not self.owner_watch:
                self.owner_watch = Gio.bus_watch_name_on_connection(
                    invocation.get_connection(), sender, Gio.BusNameWatcherFlags.NONE,
                    None, self._vanished)
            invocation.return_value(None)
            super().refresh()
            return
        if self.owner_sender != sender:
            invocation.return_dbus_error(ERROR + "NotAuthorized", "claim the target first")
            return
        if method == "ReleaseTarget":
            self._release()
            invocation.return_value(None)
        elif method == "SetTargetVisible":
            self.visible = bool(params.unpack()[0])
            self._pulse(self.visible)
            invocation.return_value(None)
        elif method == "Presented":
            self._broker("Presented", ("t", params.unpack()[0]), invocation)
        else:
            super().call(method, params, invocation)

    def set_property(self, name, value):
        if name == "FallbackEnabled" and self.settings is not None:
            self.settings.set_boolean(self.SETTINGS_KEY, value.unpack())
            super().refresh()
            return True
        return False


class Haptics1(Interface):
    """The vibration motor, for desktop integrations (keyboard feedback…)."""

    NAME = PREFIX + "Haptics1"
    XML = """
  <interface name="io.github.agcarbajo.GalaxyCompanion.Haptics1">
    <property name="Available" type="b" access="read"/>
    <method name="Vibrate"><arg name="duration_ms" type="u" direction="in"/><arg name="magnitude" type="u" direction="in"/></method>
    <method name="KeyPress"/>
  </interface>"""

    # The on-screen keyboard's three strengths, as the Galaxy Companion window.
    KEY_PRESS_MS = (24, 42, 66)
    MAX_MS = 1000

    haptics = None     # set by Api: a callable returning the service's motor

    def _motor(self):
        motor = self.haptics() if self.haptics else None
        return motor if motor is not None and getattr(motor, "available", False) else None

    def values(self):
        return {"Available": ("b", self._motor() is not None)}

    def call(self, method, params, invocation):
        motor = self._motor()
        if motor is None:
            self._not_available(invocation, "vibration motor")
            return
        if method == "Vibrate":
            duration, magnitude = params.unpack()
            if not 0 < duration <= self.MAX_MS or magnitude > 65535:
                invocation.return_dbus_error(ERROR + "InvalidArgument",
                                             f"duration 1-{self.MAX_MS} ms, magnitude 0-65535")
                return
        elif method == "KeyPress":
            settings = Gio.Settings.new("io.github.agcarbajo.GalaxyCompanion")
            strength = min(3, max(1, settings.get_int("keyboard-haptics-strength")))
            duration, magnitude = self.KEY_PRESS_MS[strength - 1], 65535
        else:
            super().call(method, params, invocation)
            return
        if motor.vibrate(duration, magnitude):
            invocation.return_value(None)
        else:
            invocation.return_dbus_error(ERROR + "Failed", "the motor did not accept the pulse")


class DualBoot1(Interface):
    """Which system boots, and switching, through the boot-set helpers.

    Reading the boot partitions needs root, so the status comes from
    galaxy-companion-boot-status (polkit: allowed for the active session) and
    is read when the service starts and on Refresh, not every second.
    Switching runs galaxy-companion-boot-switch, which asks for the password
    unless the owner turned that off in Galaxy Companion.
    """

    NAME = PREFIX + "DualBoot1"
    XML = """
  <interface name="io.github.agcarbajo.GalaxyCompanion.DualBoot1">
    <property name="Available" type="b" access="read"/>
    <property name="Systems" type="a(sssb)" access="read"/>
    <property name="Running" type="s" access="read"/>
    <property name="Next" type="s" access="read"/>
    <property name="RebootModes" type="as" access="read"/>
    <method name="Refresh"/>
    <method name="SwitchTo"><arg name="system" type="s" direction="in"/><arg name="reboot" type="b" direction="in"/></method>
    <method name="RebootInto"><arg name="mode" type="s" direction="in"/></method>
  </interface>"""

    def __init__(self, *args):
        super().__init__(*args)
        self.status = {}
        self.reading = False
        self.last_try = 0
        if boot_sets.available():
            GLib.idle_add(self._read)

    RETRY_S = 30

    def refresh(self):
        # polkit lets only the active session read the partitions: a service
        # started at the greeter tries again until the owner has logged in.
        now = GLib.get_monotonic_time() // 1_000_000
        if (boot_sets.available() and not self.status.get("sets") and not self.reading
                and now - self.last_try >= self.RETRY_S):
            self._read()
        super().refresh()

    def _read(self, invocation=None):
        if self.reading:
            if invocation:
                invocation.return_value(None)
            return False
        self.reading = True
        self.last_try = GLib.get_monotonic_time() // 1_000_000
        try:
            process = Gio.Subprocess.new(["pkexec", boot_sets.STATUS_HELPER],
                                         Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error as error:
            self.reading = False
            if invocation:
                invocation.return_dbus_error(ERROR + "Failed", error.message)
            return False

        def done(proc, result):
            self.reading = False
            try:
                _ok, output, _err = proc.communicate_utf8_finish(result)
                self.status = json.loads(output or "{}") if proc.get_exit_status() == 0 else self.status
            except (GLib.Error, ValueError):
                pass
            super(DualBoot1, self).refresh()
            if invocation:
                invocation.return_value(None)

        process.communicate_utf8_async(None, None, done)
        return False

    def values(self):
        sets = self.status.get("sets", [])
        current = self.status.get("current") or ""
        return {
            "Available": ("b", boot_sets.available()),
            "Systems": ("a(sssb)", [(e.get("id", ""), e.get("label", ""), e.get("kind", ""),
                                     bool(e.get("complete"))) for e in sets]),
            "Running": ("s", self.status.get("running", current) or ""),
            "Next": ("s", current),
            "RebootModes": ("as", boot_sets.reboot_modes()),
        }

    def call(self, method, params, invocation):
        if method == "RebootInto":
            mode = params.unpack()[0]
            if mode not in boot_sets.reboot_modes():
                invocation.return_dbus_error(ERROR + "InvalidArgument", f"cannot restart into {mode!r}")
                return
            self._privileged([boot_sets.REBOOT_MODE_HELPER, mode], invocation)
            return
        if not boot_sets.available():
            self._not_available(invocation, "dual boot")
            return
        if method == "Refresh":
            self._read(invocation)
        elif method == "SwitchTo":
            system, reboot = params.unpack()
            known = {e.get("id") for e in self.status.get("sets", []) if e.get("complete")}
            if system not in known:
                invocation.return_dbus_error(ERROR + "InvalidArgument", f"no complete system {system!r}")
                return
            argv = [boot_sets.SWITCH_HELPER, system] + (["--reboot"] if reboot else [])
            self._privileged(argv, invocation)
            GLib.timeout_add_seconds(1, self._read)
        else:
            super().call(method, params, invocation)


INTERFACES = (Device1, Flashlight1, Battery1, Pen1, FingerprintTarget1, Haptics1, DualBoot1)


class Api:
    """Every versioned interface, registered on one object."""

    def __init__(self, hardware=None, haptics=None):
        """hardware: a callable returning the service's current State;
        haptics: one returning its vibration motor."""
        self.hardware = hardware
        self.haptics = haptics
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
            if cls is Haptics1:
                interface.haptics = self.haptics
            self.interfaces[cls.NAME] = interface
            self.registrations.append(connection.register_object(
                path, info,
                lambda _c, _s, _p, _i, method, params, invocation, it=interface:
                    it.call(method, params, invocation),
                lambda _c, _s, _p, _i, name, it=interface: it.get(name),
                lambda _c, _s, _p, _i, name, value, it=interface: it.set_property(name, value),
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
