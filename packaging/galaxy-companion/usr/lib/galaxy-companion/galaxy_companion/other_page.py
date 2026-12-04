# SPDX-License-Identifier: MIT
"""Settings that fit no other page.  The page exists only when one applies."""
from gi.repository import Adw, Gio, GLib, Gtk

from . import charge_limit
from . import device
from .hardware import ApiInterface
from .i18n import _

CHARGE_HELPER = "/usr/libexec/galaxy-companion-charge-limit"


def _limit_here():
    """The charge limit lives on the battery page when the device has one."""
    from . import battery_info
    return charge_limit.available() and not battery_info.available()


def has_options():
    return _limit_here() or device.current().has("bixby-key")


class OtherPage(Adw.PreferencesPage):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.set_margin_top(18)
        self.set_margin_bottom(18)
        if device.current().has("bixby-key"):
            self.add(self._bixby_group())
        if _limit_here():
            self.add(ChargeLimitGroup())

    # -- Bixby button ---------------------------------------------------------

    def _bixby_group(self):
        """The same actions and chooser as the S Pen button."""
        group = Adw.PreferencesGroup(title=_("Bixby button"), description=_(
            "Choose what the side button below the volume keys does."))
        for gesture, title, subtitle in (
                ("single-press", _("Single press"), _("Press and release the Bixby button")),
                ("double-press", _("Double press"), _("Press the button twice")),
                ("long-press", _("Press and hold"), _("Keep the button pressed"))):
            group.add(self.window._action_row(f"bixby-{gesture}", title, subtitle))
        return group


class ChargeLimitGroup(Adw.PreferencesGroup):
    """Stop charging at a chosen level: on the battery page, or here without one.

    Changes go through the service's Battery1 interface (docs/dbus-api.md),
    which runs the same helper through polkit; without the service the group
    runs the helper itself.
    """

    def __init__(self, title=None, description=None, api=None):
        super().__init__(
            title=_("Battery") if title is None else title,
            description=_(
                "Keeping the battery below a full charge makes it last longer, which helps "
                "a device that stays plugged in most of the time.") if description is None else description)
        self.api = api if api is not None else ApiInterface("Battery1")
        state = charge_limit.load()
        self.levels = charge_limit.levels()
        self._applying = False
        self._pending = False
        self.limit_switch = Adw.SwitchRow(title=_("Limit charging"), active=state["enabled"],
                                          subtitle=_("Stop charging before the battery is full"))
        self.limit_level = Adw.ComboRow(title=_("Charge up to"), model=Gtk.StringList.new(
            [f"{level} %" for level in self.levels]), visible=state["enabled"])
        self.limit_level.set_selected(self.levels.index(state["limit"]))
        self.refresh_level()
        self.limit_switch.connect("notify::active", self._limit_changed)
        self.limit_level.connect("notify::selected", self._limit_changed)
        self.add(self.limit_switch)
        self.add(self.limit_level)
        self.api.connect("changed", lambda *_args: self._sync())

    def _state(self):
        if self.api.connected and self.api.get("ChargeLimitAvailable", False):
            return {"enabled": self.api.get("ChargeLimitEnabled", False),
                    "limit": self.api.get("ChargeLimit", 0)}
        return charge_limit.load()

    def _show(self, state):
        self._applying = True
        self.limit_switch.set_active(state["enabled"])
        if state["limit"] in self.levels:
            self.limit_level.set_selected(self.levels.index(state["limit"]))
        self.limit_level.set_visible(state["enabled"])
        self._applying = False

    def _sync(self):
        """Another program (a desktop integration, the helper) changed it."""
        if not self._pending:
            self._show(self._state())

    def refresh_level(self, level=None):
        level = charge_limit.battery_level() if level is None else level
        if level is not None:
            self.limit_level.set_subtitle(_("The battery is at {percent} %").format(percent=level))

    def _limit_changed(self, *_args):
        if self._applying:
            return
        enabled = self.limit_switch.get_active()
        limit = self.levels[self.limit_level.get_selected()]
        # The level only matters while limiting is on.
        self.limit_level.set_visible(enabled)
        if self.api.connected:
            self._pending = True
            self.api.call("SetChargeLimit", GLib.Variant("(bu)", (enabled, limit)), self._api_applied)
            return
        try:
            process = Gio.Subprocess.new(["pkexec", CHARGE_HELPER, "set", "on" if enabled else "off", str(limit)],
                                         Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            self._restore()
            return
        process.wait_check_async(None, self._limit_applied)

    def _limit_applied(self, process, result):
        try:
            process.wait_check_finish(result)
        except GLib.Error:
            self._restore()

    def _api_applied(self, error):
        self._pending = False
        if error:
            self._restore()
        else:
            self._sync()

    def _restore(self):
        """Show what is really in effect after a refused or failed change."""
        self._show(self._state())
        self.limit_level.set_subtitle(_("Couldn't change the charge limit"))
