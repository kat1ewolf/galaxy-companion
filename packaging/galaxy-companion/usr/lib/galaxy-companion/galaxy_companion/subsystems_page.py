# SPDX-License-Identifier: MIT
"""Subsystems page: optional support for programs made for other systems.

One group per subsystem.  Each one is downloaded with dnf on request and can
be removed again; a clean installation has none.  Every change goes through
pkexec and galaxy-companion-subsystems, so it asks for an administrator's
password.  See subsystems.py and docs/subsystems.md.
"""
from gi.repository import Adw, Gio, GLib, Gtk

from . import subsystems
from .i18n import _

ORDERING_CHOICES = ("standard", "strict", "fast")
GRAPHICS_CHOICES = ("emulated", "host")


class SubsystemsPage(Adw.PreferencesPage):
    def __init__(self, window):
        super().__init__(margin_top=18, margin_bottom=18)
        self.window = window
        self.busy = False
        self.syncing = False

        intro = Adw.PreferencesGroup(
            description=_("Run programs made for other systems. Each subsystem is "
                          "downloaded only when you install it, and can be removed again."),
        )
        self.add(intro)

        self.x86_group = Adw.PreferencesGroup(
            title=_("x86 programs"),
            description=_("Run Linux programs built for Intel and AMD processors, "
                          "with FEX. They start like any other program."),
        )
        self.add(self.x86_group)

        self.x86_state = Adw.ActionRow(title=_("x86 support"))
        self.x86_state.add_prefix(Gtk.Image(icon_name="application-x-executable-symbolic"))
        self.x86_spinner = Adw.Spinner(visible=False)
        self.x86_state.add_suffix(self.x86_spinner)
        self.x86_button = Gtk.Button(valign=Gtk.Align.CENTER)
        self.x86_button.connect("clicked", self._x86_install_clicked)
        self.x86_state.add_suffix(self.x86_button)
        self.x86_group.add(self.x86_state)

        self.x86_enabled = Adw.SwitchRow(
            title=_("Run x86 programs automatically"),
            subtitle=_("Start x86 programs directly, the same way as programs made for this tablet."),
        )
        self.x86_enabled.connect("notify::active", self._x86_enabled_changed)
        self.x86_group.add(self.x86_enabled)

        self.x86_settings = Adw.PreferencesGroup(
            title=_("x86 settings"),
            description=_("Changes apply to x86 programs started afterwards."),
        )
        self.add(self.x86_settings)

        self.ordering = Adw.ComboRow(
            title=_("Memory ordering"),
            subtitle=_("x86 processors keep memory accesses in order; this tablet's does "
                       "not, so FEX adds the ordering."),
            model=Gtk.StringList.new([_("Standard"), _("Strict (most compatible, slower)"),
                                      _("Fast (may break some programs)")]),
        )
        self.ordering.connect("notify::selected", self._x86_settings_changed)
        self.x86_settings.add(self.ordering)

        self.graphics = Adw.ComboRow(
            title=_("Graphics drivers"),
            subtitle=_("The tablet's own drivers are faster; the x86 drivers are emulated "
                       "like the rest of the program."),
            model=Gtk.StringList.new([_("x86 drivers (emulated)"), _("Tablet's drivers")]),
        )
        self.graphics.connect("notify::selected", self._x86_settings_changed)
        self.x86_settings.add(self.graphics)

        self.size_row = Adw.ActionRow(title=_("Storage used"))
        self.size_label = Gtk.Label(css_classes=["dim-label"])
        self.size_row.add_suffix(self.size_label)
        self.x86_settings.add(self.size_row)

        self._refresh()

    # -- state -------------------------------------------------------------------

    def _refresh(self):
        status = subsystems.x86_status()
        self.syncing = True
        try:
            if not status.supported:
                self.x86_state.set_subtitle(_("Not available on this device"))
                self.x86_button.set_visible(False)
                self.x86_enabled.set_visible(False)
                self.x86_settings.set_visible(False)
                return
            self.x86_button.set_visible(True)
            if status.installed:
                self.x86_state.set_subtitle(
                    _("Installed and on") if status.enabled else _("Installed, turned off"))
                self.x86_button.set_label(_("Uninstall"))
                self.x86_button.remove_css_class("suggested-action")
                self.x86_button.add_css_class("destructive-action")
            else:
                self.x86_state.set_subtitle(_("Not installed · about 1 GB to download"))
                self.x86_button.set_label(_("Install"))
                self.x86_button.remove_css_class("destructive-action")
                self.x86_button.add_css_class("suggested-action")
            self.x86_enabled.set_visible(status.installed)
            self.x86_enabled.set_active(status.enabled)
            self.x86_settings.set_visible(status.installed)
            self.ordering.set_selected(ORDERING_CHOICES.index(status.settings.ordering))
            self.graphics.set_selected(GRAPHICS_CHOICES.index(status.settings.graphics))
            self.size_label.set_label(subsystems.human_size(status.size))
        finally:
            self.syncing = False
        self._set_sensitive(not self.busy)

    def _set_sensitive(self, sensitive):
        for widget in (self.x86_button, self.x86_enabled, self.ordering, self.graphics):
            widget.set_sensitive(sensitive)
        self.x86_spinner.set_visible(not sensitive)

    # -- actions -----------------------------------------------------------------

    def _x86_install_clicked(self, _button):
        if subsystems.x86_status().installed:
            dialog = Adw.AlertDialog(
                heading=_("Uninstall x86 support?"),
                body=_("x86 programs will no longer start. Your own files are not removed."),
            )
            dialog.add_response("cancel", _("Cancel"))
            dialog.add_response("uninstall", _("Uninstall"))
            dialog.set_response_appearance("uninstall", Adw.ResponseAppearance.DESTRUCTIVE)

            def response(_dialog, answer):
                if answer == "uninstall":
                    self._run(["uninstall", subsystems.X86], _("Removing x86 support…"),
                              _("x86 support could not be removed"))
            dialog.connect("response", response)
            dialog.present(self.window)
            return
        self._run(["install", subsystems.X86],
                  _("Downloading and installing x86 support. This can take several minutes."),
                  _("x86 support could not be installed"))

    def _x86_enabled_changed(self, row, _param):
        if self.syncing or self.busy:
            return
        command = "enable" if row.get_active() else "disable"
        self._run([command, subsystems.X86], None, _("x86 support could not be changed"))

    def _x86_settings_changed(self, _row, _param):
        if self.syncing or self.busy:
            return
        ordering = ORDERING_CHOICES[self.ordering.get_selected()]
        graphics = GRAPHICS_CHOICES[self.graphics.get_selected()]
        self._run(["configure", subsystems.X86, ordering, graphics], None,
                  _("x86 settings could not be saved"))

    def _run(self, arguments, working, failure):
        self.busy = True
        self._set_sensitive(False)
        if working:
            self.x86_state.set_subtitle(working)
        try:
            process = Gio.Subprocess.new(["pkexec", subsystems.HELPER, *arguments],
                                         Gio.SubprocessFlags.STDERR_PIPE
                                         | Gio.SubprocessFlags.STDOUT_SILENCE)
        except GLib.Error as error:
            self._done(False, error.message, failure)
            return
        process.communicate_utf8_async(None, None, self._finished, failure)

    def _finished(self, process, result, failure):
        try:
            _ok, _out, err = process.communicate_utf8_finish(result)
        except GLib.Error as error:
            self._done(False, error.message, failure)
            return
        status = process.get_exit_status() if process.get_if_exited() else -1
        # 126/127: pkexec's own refusal (authentication dismissed): no message.
        cancelled = status in (126, 127)
        self._done(process.get_successful() or cancelled, (err or "").strip(), failure)

    def _done(self, ok, message, failure):
        self.busy = False
        if not ok:
            dialog = Adw.AlertDialog(heading=failure, body=message or "")
            dialog.add_response("close", _("Close"))
            dialog.present(self.window)
        self._refresh()
