# SPDX-License-Identifier: MIT
"""The Sound page: the speaker equalizer, with presets as in One UI.

Picking a preset or moving a band changes the speakers at once and is kept
for the next login (equalizer.py). Moving a band switches to Custom, starting
from what was playing.
"""
from gi.repository import Adw, GLib, Gtk

from . import equalizer
from .i18n import _

# Shown in this order; the keys are equalizer.CHOICES.
TITLES = {
    'balanced': (lambda: _("Balanced"), lambda: _("The speakers as tuned for this tablet")),
    'bass-boost': (lambda: _("Bass boost"), lambda: _("More low end")),
    'smooth': (lambda: _("Smooth"), lambda: _("Warmer, with softer highs")),
    'dynamic': (lambda: _("Dynamic"), lambda: _("Deeper bass and brighter highs")),
    'clear': (lambda: _("Clear"), lambda: _("Voices and detail brought forward")),
    'treble-boost': (lambda: _("Treble boost"), lambda: _("More high end")),
    'custom': (lambda: _("Custom"), lambda: _("Set each band yourself")),
}
# How often a dragged slider updates the speakers.
APPLY_INTERVAL_MS = 60


def band_label(frequency):
    return f"{frequency // 1000}k" if frequency >= 1000 else str(frequency)


class SoundPage(Adw.PreferencesPage):
    def __init__(self, _window=None, settings_path=None, applier=None):
        super().__init__(margin_top=18, margin_bottom=18)
        self.settings_path = settings_path
        self.applier = applier or equalizer.apply
        self.settings = equalizer.load(settings_path)
        self._syncing = False
        self._pending = None

        presets = Adw.PreferencesGroup(
            title=_("Equalizer"),
            description=_("How the built-in speakers sound. Headphones and Bluetooth are not changed."),
        )
        self.checks = {}
        group_leader = None
        for key in equalizer.CHOICES:
            title, subtitle = TITLES[key]
            row = Adw.ActionRow(title=title(), subtitle=subtitle())
            check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
            if group_leader is None:
                group_leader = check
            else:
                check.set_group(group_leader)
            check.connect("toggled", self._preset_toggled, key)
            row.add_prefix(check)
            row.set_activatable_widget(check)
            presets.add(row)
            self.checks[key] = check
        self.add(presets)

        bands = Adw.PreferencesGroup(
            title=_("Bands"),
            description=_("From -10 to +6 dB. Moving a band switches to Custom."),
        )
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6, homogeneous=True,
                      margin_top=12, margin_bottom=12, margin_start=6, margin_end=6)
        self.scales = []
        for frequency in equalizer.FREQUENCIES:
            column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            scale = Gtk.Scale.new_with_range(Gtk.Orientation.VERTICAL,
                                             equalizer.MIN_DB, equalizer.MAX_DB, 0.5)
            scale.set_inverted(True)          # boost upwards
            scale.set_draw_value(True)
            scale.set_value_pos(Gtk.PositionType.TOP)
            scale.set_digits(1)
            scale.set_size_request(-1, 200)
            scale.set_vexpand(True)
            scale.add_mark(0, Gtk.PositionType.RIGHT, None)
            scale.update_property([Gtk.AccessibleProperty.LABEL], [f"{frequency} Hz"])
            scale.connect("value-changed", self._band_changed)
            column.append(scale)
            column.append(Gtk.Label(label=band_label(frequency), css_classes=["caption", "dim-label"]))
            box.append(column)
            self.scales.append(scale)
        frame = Gtk.Frame(child=box, css_classes=["view"])
        bands.add(frame)
        self.add(bands)

        self.connect("map", lambda *_args: self.sync())
        self.sync()

    def sync(self):
        """Show the saved choice (another window may have changed it)."""
        self.settings = equalizer.load(self.settings_path)
        self._syncing = True
        self.checks[self.settings.preset].set_active(True)
        for scale, gain in zip(self.scales, self.settings.gains):
            scale.set_value(gain)
        self._syncing = False

    def _commit(self, apply_now=True):
        try:
            equalizer.save(self.settings, self.settings_path)
        except OSError:
            pass
        if apply_now:
            self.applier(self.settings.gains)

    def _preset_toggled(self, check, key):
        if self._syncing or not check.get_active() or key == self.settings.preset:
            return
        self.settings.preset = key
        self._syncing = True
        for scale, gain in zip(self.scales, self.settings.gains):
            scale.set_value(gain)
        self._syncing = False
        self._commit()

    def _band_changed(self, _scale):
        if self._syncing:
            return
        self.settings.custom = tuple(equalizer.clamp(s.get_value()) for s in self.scales)
        if self.settings.preset != equalizer.CUSTOM:
            self.settings.preset = equalizer.CUSTOM
            self._syncing = True
            self.checks[equalizer.CUSTOM].set_active(True)
            self._syncing = False
        # While dragging, update the speakers a few times a second rather
        # than for every step.
        if self._pending is None:
            self._pending = GLib.timeout_add(APPLY_INTERVAL_MS, self._flush)

    def _flush(self):
        self._pending = None
        self._commit()
        return GLib.SOURCE_REMOVE
