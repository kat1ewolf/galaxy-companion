# SPDX-License-Identifier: MIT
"""Home page: which device this is.

Updating Galaxy Companion itself from here was removed (2026-11-17): it is
to be reworked together with system updates.  app_update.py stays for that.
"""
from gi.repository import Adw, Gtk

from . import system_summary
from .i18n import _

FORM_FACTOR_ICONS = {
    "tablet": "galaxy-companion-tablet",
    "phone": "galaxy-companion-phone",
    "foldable": "galaxy-companion-foldable",
}


def info_row(title, value):
    row = Adw.ActionRow(title=title)
    # One line while it fits; a long SoC name wraps instead of widening the row.
    label = Gtk.Label(label=value, selectable=True, wrap=True, natural_wrap_mode=Gtk.NaturalWrapMode.NONE,
                      xalign=1, justify=Gtk.Justification.RIGHT, css_classes=["dim-label"])
    row.add_suffix(label)
    return row


class HomePage(Adw.PreferencesPage):
    def __init__(self, window):
        super().__init__()
        self.window = window
        device = window.device
        self.set_margin_top(18)
        self.set_margin_bottom(18)

        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, halign=Gtk.Align.CENTER)
        icon = Gtk.Image(icon_name=FORM_FACTOR_ICONS.get(device.form_factor, FORM_FACTOR_ICONS["phone"]),
                         pixel_size=160, margin_bottom=12)
        icon.update_property([Gtk.AccessibleProperty.LABEL], [{
            "tablet": _("Tablet"), "phone": _("Phone"), "foldable": _("Foldable"),
        }.get(device.form_factor, _("Phone"))])
        hero.append(icon)
        hero.append(Gtk.Label(label=device.name, wrap=True, justify=Gtk.Justification.CENTER,
                              css_classes=["title-1"]))
        if device.model:
            hero.append(Gtk.Label(label=device.model, css_classes=["title-4", "dim-label"]))
        top = Adw.PreferencesGroup()
        top.add(hero)
        self.add(top)

        details = Adw.PreferencesGroup()
        unknown = _("Unknown")
        details.add(info_row(_("Processor"), system_summary.processor() or unknown))
        details.add(info_row(_("Memory"), system_summary.marketed_memory(system_summary.memory_kib()) or unknown))
        system = system_summary.os_release().get("PRETTY_NAME")
        if system:
            details.add(info_row(_("System"), system))
        self.add(details)

    def show_empty_note(self):
        """Explain an otherwise lonely home page: there is nothing else to show."""
        self.add(Adw.PreferencesGroup(description=_(
            "Galaxy Companion did not find an S Pen, a keyboard cover, a vibration "
            "motor or a fingerprint reader on this {device}. A device profile can "
            "describe the hardware it cannot find on its own."
        ).format(device=self.window.device.name)))
