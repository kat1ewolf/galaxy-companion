# SPDX-License-Identifier: MIT
"""Battery: the live level and readings, the charge limit, fast charging and
what stays on in sleep (double tap to wake, Wi-Fi).

Shown when the profile lists `battery`.  The readings come from
battery_info every two seconds while the page is on screen, and the time
left from UPower, which already averages it.
"""
from gi.repository import Adw, Gio, GLib, Gtk

from . import battery_info
from . import charge_limit
from . import double_tap
from . import fast_charge
from . import wifi_sleep
from .hardware import ApiInterface
from .i18n import _
from .other_page import CHARGE_HELPER, ChargeLimitGroup

REFRESH_SECONDS = 2
UPOWER = ("org.freedesktop.UPower", "/org/freedesktop/UPower/devices/DisplayDevice",
          "org.freedesktop.UPower.Device")


def _volts(value):
    return f"{value:.2f} V"


def _amps(value):
    return f"{value * 1000:+.0f} mA" if abs(value) < 1 else f"{value:+.2f} A"


def _watts(value):
    return f"{value:+.1f} W"


class BatteryPage(Adw.PreferencesPage):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.set_margin_top(18)
        self.set_margin_bottom(18)
        self._timer = 0
        self._fast_applying = False
        self._fast_pending = False
        # Changes go through the service's Battery1 interface
        # (docs/dbus-api.md); without the service, through the helper.
        self.api = ApiInterface("Battery1")
        self.api.connect("changed", lambda *_args: self._fast_sync())
        self.upower = None
        try:
            self.upower = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SYSTEM, Gio.DBusProxyFlags.NONE, None, *UPOWER, None)
        except GLib.Error:
            pass

        self.add(self._hero_group())
        self.add(self._charging_group())
        if charge_limit.available():
            self.limit_group = ChargeLimitGroup(
                api=self.api,
                title=_("Battery protection"),
                description=_("Stopping before a full charge makes the battery last longer, "
                              "which helps a tablet that stays plugged in most of the time. "
                              "Charging resumes 5 % below the limit."))
            self.add(self.limit_group)
        else:
            self.limit_group = None
        if double_tap.available() or wifi_sleep.available():
            self.add(self._sleep_group())
        self.add(self._details_group())

        self.connect("map", self._mapped)
        self.connect("unmap", self._unmapped)
        self.refresh()

    # -- layout --------------------------------------------------------------

    def _hero_group(self):
        group = Adw.PreferencesGroup()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_top(12)
        box.set_margin_bottom(6)
        self.level_label = Gtk.Label(css_classes=["title-1"])
        self.status_label = Gtk.Label(css_classes=["dim-label"], wrap=True,
                                      justify=Gtk.Justification.CENTER)
        self.level_bar = Gtk.LevelBar(min_value=0, max_value=100, height_request=14)
        self.level_bar.set_margin_start(24)
        self.level_bar.set_margin_end(24)
        for name, value in (("low", 15), ("high", 50), ("full", 100)):
            self.level_bar.add_offset_value(name, value)
        box.append(self.level_label)
        box.append(self.status_label)
        box.append(self.level_bar)
        group.add(box)
        return group

    def _charging_group(self):
        group = Adw.PreferencesGroup(title=_("Charging"))
        self.charger_row = Adw.ActionRow(title=_("Charger"))
        self.charger_row.add_prefix(Gtk.Image(icon_name="ac-adapter-symbolic"))
        group.add(self.charger_row)
        self.power_row, self.power_value = self._value_row(
            _("Battery power"), _("Positive while charging"), "power-profile-performance-symbolic")
        group.add(self.power_row)
        self.fast_row = None
        if fast_charge.available():
            adapter = fast_charge.config().get("adapter", "USB PD PPS")
            self.fast_row = Adw.SwitchRow(
                title=_("Fast charging"),
                subtitle=_("Charge faster with an adapter that supports it ({adapter}). "
                           "When off, every adapter charges at normal speed, which is "
                           "gentler on the battery.").format(adapter=adapter),
                active=fast_charge.enabled())
            self.fast_row.add_prefix(Gtk.Image(icon_name="battery-level-100-charging-symbolic"))
            self.fast_state = Gtk.Label(css_classes=["dim-label"], valign=Gtk.Align.CENTER)
            self.fast_row.add_suffix(self.fast_state)
            self.fast_row.connect("notify::active", self._fast_changed)
            group.add(self.fast_row)
        return group

    def _sleep_group(self):
        group = Adw.PreferencesGroup(title=_("Sleep"))
        if double_tap.available():
            group.add(self._double_tap_row())
        if wifi_sleep.available():
            group.add(self._wifi_sleep_row())
        return group

    def _double_tap_row(self):
        self.double_tap_row = Adw.SwitchRow(
            title=_("Double tap to wake"),
            subtitle=_("Wake the tablet with a double tap on the screen. The touchscreen "
                       "stays on in a low-power mode while asleep, which uses some battery."),
            active=double_tap.enabled())
        self.double_tap_row.add_prefix(Gtk.Image(icon_name="input-touchscreen-symbolic"))
        self._double_tap_applying = False
        self.double_tap_row.connect("notify::active", self._double_tap_changed)
        return self.double_tap_row

    def _wifi_sleep_row(self):
        self.wifi_sleep_row = Adw.SwitchRow(
            title=_("Stay connected to Wi-Fi while asleep"),
            subtitle=_("Wi-Fi stays connected in sleep, so the tablet is back online at "
                       "once when it wakes and can be woken over the network (Wake-on-LAN). "
                       "Uses some battery. Starts working after the next sleep."),
            active=wifi_sleep.enabled())
        self.wifi_sleep_row.add_prefix(Gtk.Image(icon_name="network-wireless-symbolic"))
        self._wifi_sleep_applying = False
        self.wifi_sleep_row.connect("notify::active", self._wifi_sleep_changed)
        return self.wifi_sleep_row

    def _wifi_sleep_changed(self, row, _param):
        if self._wifi_sleep_applying:
            return
        try:
            process = Gio.Subprocess.new(
                ["pkexec", CHARGE_HELPER, "wifi-sleep", "on" if row.get_active() else "off"],
                Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            self._wifi_sleep_restore()
            return
        process.wait_check_async(None, self._wifi_sleep_applied)

    def _wifi_sleep_applied(self, process, result):
        try:
            process.wait_check_finish(result)
        except GLib.Error:
            self._wifi_sleep_restore()

    def _wifi_sleep_restore(self):
        self._wifi_sleep_applying = True
        self.wifi_sleep_row.set_active(wifi_sleep.enabled())
        self._wifi_sleep_applying = False

    def _double_tap_changed(self, row, _param):
        if self._double_tap_applying:
            return
        try:
            process = Gio.Subprocess.new(
                ["pkexec", CHARGE_HELPER, "double-tap", "on" if row.get_active() else "off"],
                Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            self._double_tap_restore()
            return
        process.wait_check_async(None, self._double_tap_applied)

    def _double_tap_applied(self, process, result):
        try:
            process.wait_check_finish(result)
        except GLib.Error:
            self._double_tap_restore()

    def _double_tap_restore(self):
        self._double_tap_applying = True
        self.double_tap_row.set_active(double_tap.enabled())
        self._double_tap_applying = False

    def _details_group(self):
        group = Adw.PreferencesGroup(title=_("Details"), description=_(
            "Live readings from the fuel gauge and charger, refreshed every two seconds."))
        self.details = {}
        for key, title in (
                ("voltage", _("Voltage")),
                ("voltage_avg", _("Average voltage")),
                ("voltage_ocv", _("Open-circuit voltage")),
                ("current", _("Current")),
                ("current_avg", _("Average current")),
                ("temperature", _("Temperature")),
                ("health", _("Health")),
                ("cycles", _("Charge cycles")),
                ("design_capacity", _("Design capacity")),
                ("full_capacity", _("Full charge capacity")),
                ("design_voltage", _("Design voltage")),
                ("limit", _("Charge thresholds")),
                ("technology", _("Technology"))):
            row, value = self._value_row(title)
            self.details[key] = (row, value)
            group.add(row)
        return group

    @staticmethod
    def _value_row(title, subtitle=None, icon=None):
        row = Adw.ActionRow(title=title)
        if subtitle:
            row.set_subtitle(subtitle)
        if icon:
            row.add_prefix(Gtk.Image(icon_name=icon))
        value = Gtk.Label(css_classes=["dim-label", "numeric"], valign=Gtk.Align.CENTER,
                          selectable=True)
        row.add_suffix(value)
        return row, value

    # -- refreshing ----------------------------------------------------------

    def _mapped(self, *_args):
        self.refresh()
        if not self._timer:
            self._timer = GLib.timeout_add_seconds(REFRESH_SECONDS, self._tick)

    def _unmapped(self, *_args):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _tick(self):
        self.refresh()
        return GLib.SOURCE_CONTINUE

    def _upower_seconds(self, name):
        if self.upower is None:
            return None
        value = self.upower.get_cached_property(name)
        return value.unpack() if value is not None else None

    def refresh(self):
        info = battery_info.read()
        self._refresh_hero(info)
        self._refresh_charging(info)
        self._refresh_details(info)
        if self.limit_group is not None and info["level"] is not None:
            self.limit_group.refresh_level(info["level"])

    def _refresh_hero(self, info):
        level = info["level"]
        self.level_label.set_label(f"{level} %" if level is not None else _("Unknown"))
        self.level_bar.set_value(level or 0)
        status = info["status"]
        if status == "Charging":
            fast = fast_charge.running() if fast_charge.available() else None
            text = _("Fast charging") if fast else _("Charging")
            left = battery_info.format_duration(self._upower_seconds("TimeToFull"))
            if left:
                text = _("{state} · {time} until full").format(state=text, time=left)
        elif status == "Discharging":
            text = _("On battery")
            left = battery_info.format_duration(self._upower_seconds("TimeToEmpty"))
            if left:
                text = _("On battery · about {time} left").format(time=left)
        elif status == "Full":
            text = _("Fully charged")
        elif status == "Not charging":
            end = info["limit_end"]
            if end is not None and end < 100 and level is not None and level >= end - 1:
                text = _("Plugged in · holding at the {percent} % limit").format(percent=end)
            else:
                text = _("Plugged in, not charging")
        else:
            text = status or ""
        self.status_label.set_label(text)

    def _refresh_charging(self, info):
        if info["plugged"]:
            name = battery_info.adapter_name(info) or _("Connected")
            parts = [name]
            watts = battery_info.adapter_power(info)
            if watts:
                parts.append(f"{info['adapter_voltage']:.1f} V · {info['adapter_current']:.2f} A "
                             f"({watts:.0f} W)")
            self.charger_row.set_subtitle(" · ".join(parts))
        else:
            self.charger_row.set_subtitle(_("Not plugged in"))
        power = info["power"]
        self.power_row.set_visible(power is not None)
        if power is not None:
            self.power_value.set_label(_watts(power))
        if self.fast_row is not None:
            self.fast_row.set_sensitive(fast_charge.present())
            running = fast_charge.running()
            if not fast_charge.present():
                self.fast_state.set_label(_("Unavailable"))
            elif running:
                self.fast_state.set_label(_("In use"))
            else:
                self.fast_state.set_label("")

    def _refresh_details(self, info):
        values = {
            "voltage": info["voltage"] is not None and _volts(info["voltage"]),
            "voltage_avg": info["voltage_avg"] is not None and _volts(info["voltage_avg"]),
            "voltage_ocv": info["voltage_ocv"] is not None and _volts(info["voltage_ocv"]),
            "current": info["current"] is not None and _amps(info["current"]),
            "current_avg": info["current_avg"] is not None and _amps(info["current_avg"]),
            "temperature": info["temperature"] is not None and f"{info['temperature']:.1f} °C",
            "health": self._health(info),
            "cycles": info["cycles"] is not None and str(info["cycles"]),
            "design_capacity": info["design_capacity"] and f"{info['design_capacity']:,.0f} mAh",
            "full_capacity": info["full_capacity"] and f"{info['full_capacity']:,.0f} mAh",
            "design_voltage": self._design_voltage(info),
            "limit": self._thresholds(info),
            "technology": {"Li-ion": _("Lithium-ion"), "Li-poly": _("Lithium polymer")}.get(
                info["technology"], info["technology"]) if info["technology"] not in (None, "Unknown") else None,
        }
        for key, (row, label) in self.details.items():
            value = values.get(key)
            row.set_visible(bool(value))
            if value:
                label.set_label(value)

    @staticmethod
    def _health(info):
        percent = battery_info.health_percent(info)
        if percent is not None:
            return f"{percent} %"
        health = info["health"]
        return health if health not in (None, "Unknown") else None

    @staticmethod
    def _design_voltage(info):
        low, high = info["design_voltage_min"], info["design_voltage_max"]
        if low and high:
            return f"{low:.2f}–{high:.2f} V"
        if high:
            return _("up to {volts}").format(volts=_volts(high))
        return None

    @staticmethod
    def _thresholds(info):
        start, end = info["limit_start"], info["limit_end"]
        if end is None:
            return None
        if end >= 100:
            return _("No limit")
        if start is not None:
            return _("Stops at {end} %, resumes below {start} %").format(end=end, start=start)
        return _("Stops at {end} %").format(end=end)

    # -- fast charging -------------------------------------------------------

    def _fast_enabled(self):
        if self.api.connected and self.api.get("FastChargeAvailable", False):
            return self.api.get("FastCharge", False)
        return fast_charge.enabled()

    def _fast_sync(self):
        if self.fast_row is None or self._fast_pending:
            return
        self._fast_applying = True
        self.fast_row.set_active(self._fast_enabled())
        self._fast_applying = False

    def _fast_changed(self, row, _param):
        if self._fast_applying:
            return
        if self.api.connected:
            self._fast_pending = True
            self.api.call("SetFastCharge", GLib.Variant("(b)", (row.get_active(),)),
                          self._fast_api_applied)
            return
        try:
            process = Gio.Subprocess.new(
                ["pkexec", CHARGE_HELPER, "fast-charge", "on" if row.get_active() else "off"],
                Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            self._fast_restore()
            return
        process.wait_check_async(None, self._fast_applied)

    def _fast_applied(self, process, result):
        try:
            process.wait_check_finish(result)
        except GLib.Error:
            self._fast_restore()
            return
        self.refresh()

    def _fast_api_applied(self, error):
        self._fast_pending = False
        if error:
            self._fast_restore()
        else:
            self._fast_sync()
            self.refresh()

    def _fast_restore(self):
        self._fast_sync()
        self.fast_state.set_label(_("Couldn't change it"))
