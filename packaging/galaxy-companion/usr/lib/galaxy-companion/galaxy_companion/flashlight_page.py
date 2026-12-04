# SPDX-License-Identifier: MIT
"""The Flashlight page: the torch on any desktop, not only from a GNOME tile.

It goes through the service's Flashlight1 interface (docs/dbus-api.md), so
a tile or a button action that changes the LED shows here at once.  Without
the service it drives the LED through the flashlight module, as the service
itself does.
"""
from gi.repository import Adw, GLib, Gtk

from . import flashlight
from .hardware import ApiInterface
from .i18n import _


class FlashlightPage(Adw.PreferencesPage):
    def __init__(self, api=None):
        super().__init__(margin_top=18, margin_bottom=18)
        self.api = api if api is not None else ApiInterface("Flashlight1")
        group = Adw.PreferencesGroup(
            title=_("Flashlight"),
            description=_("The camera flash as a torch."),
        )
        self.switch = Adw.SwitchRow(title=_("Flashlight"))
        self.switch.add_prefix(Gtk.Image(icon_name="galaxy-companion-flashlight-symbolic"))
        self.switch.connect("notify::active", self._toggled)
        group.add(self.switch)

        row = Adw.ActionRow(title=_("Brightness"))
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 255, 1)
        self.scale.set_hexpand(True)
        self.scale.set_draw_value(False)
        self.scale.set_size_request(220, -1)
        self.scale.connect("value-changed", self._level_changed)
        row.add_suffix(self.scale)
        group.add(row)
        self.add(group)

        self._syncing = False
        self._local_change = 0
        self.api.connect("changed", lambda *_args: self.sync())
        # Without the service nothing announces changes: read back whenever
        # the page is shown.
        self.connect("map", lambda *_args: self.sync())
        self.sync()

    def _state(self):
        if self.api.connected:
            return self.api.get("Level", 0), self.api.get("PreferredLevel", 255)
        return flashlight.level(), flashlight.stored_level()

    def sync(self):
        current, preferred = self._state()
        self._syncing = True
        self.switch.set_active(current > 0)
        # While the user drags, the slider stays where the finger is rather
        # than following the replies to its own earlier positions.
        if GLib.get_monotonic_time() - self._local_change > 500_000:
            self.scale.set_value(current or preferred)
        self._syncing = False

    def _set(self, level):
        self._local_change = GLib.get_monotonic_time()
        if self.api.connected:
            self.api.call("SetLevel", GLib.Variant("(u)", (level,)), self._done)
        else:
            try:
                flashlight.set_level(level)
            except OSError:
                self.sync()

    def _done(self, error):
        if error:
            self.sync()

    def _toggled(self, row, _param):
        if self._syncing:
            return
        self._set(int(self.scale.get_value()) if row.get_active() else 0)

    def _level_changed(self, scale):
        if self._syncing or not self.switch.get_active():
            return
        self._set(int(scale.get_value()))
