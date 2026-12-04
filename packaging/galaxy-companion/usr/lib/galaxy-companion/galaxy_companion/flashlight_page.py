# SPDX-License-Identifier: MIT
"""The Flashlight page: the torch on any desktop, not only from a GNOME tile."""
from gi.repository import Adw, Gtk

from . import flashlight
from .i18n import _


class FlashlightPage(Adw.PreferencesPage):
    def __init__(self):
        super().__init__(margin_top=18, margin_bottom=18)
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
        # Read back whenever the page is shown: a tile or a button action may
        # have changed the LED meanwhile.
        self.connect("map", lambda *_args: self.sync())
        self.sync()

    def sync(self):
        current = flashlight.level()
        self._syncing = True
        self.switch.set_active(current > 0)
        self.scale.set_value(current or flashlight.stored_level())
        self._syncing = False

    def _toggled(self, row, _param):
        if self._syncing:
            return
        flashlight.set_level(int(self.scale.get_value()) if row.get_active() else 0)

    def _level_changed(self, scale):
        if self._syncing or not self.switch.get_active():
            return
        flashlight.set_level(int(scale.get_value()))
