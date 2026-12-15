# SPDX-License-Identifier: MIT
"""Subsystems page: optional support for programs made for other systems.

One group per subsystem (x86 programs with FEX, Android apps with
Droidloom).  Each one is downloaded with dnf on request and can
be removed again; a clean installation has none.  Every change goes through
pkexec and galaxy-companion-subsystems, so it asks for an administrator's
password.  See subsystems.py and docs/subsystems.md.
"""
from gi.repository import Adw, Gio, GLib, Gtk

from . import subsystems
from .i18n import N_, _

ORDERING_CHOICES = ("standard", "strict", "fast")
GRAPHICS_CHOICES = ("emulated", "host")
# Labels for subsystems.ANDROID_DENSITIES, smallest first.
ANDROID_SIZE_LABELS = (N_("Smallest"), N_("Smaller"), N_("Small"), N_("Same as the desktop"),
                       N_("Large"), N_("Largest (Droidloom's default)"))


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
            description=_("Changes apply to x86 programs started afterwards.") + "\n"
            + _("x86 processors keep memory accesses in order; this tablet's does not, so FEX "
                "adds the ordering.") + " "
            + _("The tablet's own drivers are faster; the x86 drivers are emulated like the "
                "rest of the program."),
        )
        self.add(self.x86_settings)

        self.ordering = Adw.ComboRow(
            title=_("Memory ordering"),
            model=Gtk.StringList.new([_("Standard"), _("Strict (most compatible, slower)"),
                                      _("Fast (may break some programs)")]),
        )
        self.ordering.connect("notify::selected", self._x86_settings_changed)
        self.x86_settings.add(self.ordering)

        self.graphics = Adw.ComboRow(
            title=_("Graphics drivers"),
            model=Gtk.StringList.new([_("x86 drivers (emulated)"), _("Tablet's drivers")]),
        )
        self.graphics.connect("notify::selected", self._x86_settings_changed)
        self.x86_settings.add(self.graphics)

        self.size_row = Adw.ActionRow(title=_("Storage used"))
        self.size_label = Gtk.Label(css_classes=["dim-label"])
        self.size_row.add_suffix(self.size_label)
        self.x86_settings.add(self.size_row)

        self._build_android()
        self._refresh()

    def _build_android(self):
        self.android_group = Adw.PreferencesGroup(
            title=_("Android apps"),
            description=_("Run Android apps in their own windows, with Droidloom. Opening "
                          "an APK file installs it."),
        )
        self.add(self.android_group)
        self.android_state = Adw.ActionRow(title=_("Android support"))
        self.android_state.add_prefix(Gtk.Image(icon_name="phone-symbolic"))
        self.android_spinner = Adw.Spinner(visible=False)
        self.android_state.add_suffix(self.android_spinner)
        self.android_button = Gtk.Button(valign=Gtk.Align.CENTER)
        self.android_button.connect("clicked", self._android_install_clicked)
        self.android_state.add_suffix(self.android_button)
        self.android_group.add(self.android_state)

        self.android_enabled = Adw.SwitchRow(
            title=_("Allow Android apps"),
            subtitle=_("Android starts when you open an Android app, and stops when you "
                       "stop it on the Android apps page."),
        )
        self.android_enabled.connect("notify::active", self._android_enabled_changed)
        self.android_group.add(self.android_enabled)

        self.android_settings = Adw.PreferencesGroup(title=_("Android settings"))
        self.add(self.android_settings)
        self.gapps = Adw.SwitchRow(
            title=_("Google services"),
            subtitle=_("Google Play Store and Play services (about 450 MB). Changing this "
                       "after Android has started means starting over with empty Android "
                       "storage."),
        )
        self.gapps.connect("notify::active", self._gapps_changed)
        self.android_settings.add(self.gapps)
        self.autostart = Adw.SwitchRow(
            title=_("Start Android at login"),
            subtitle=_("Off, Android starts when you open an Android app or an APK file, "
                       "and uses no memory or battery until then."),
        )
        self.autostart.connect("notify::active", self._autostart_changed)
        self.android_settings.add(self.autostart)
        self.alarms = Adw.SwitchRow(
            title=_("Android alarms wake the tablet"),
            subtitle=_("On, apps' timed notifications and reminders arrive while the tablet "
                       "sleeps, at some cost in battery. Off, they wait until you wake it; "
                       "alarm clocks still ring. Applies when Android next starts."),
        )
        self.alarms.connect("notify::active", self._alarms_changed)
        self.android_settings.add(self.alarms)
        self.android_size = Adw.ComboRow(
            title=_("App size"),
            subtitle=_("How big Android apps draw their text and controls. Open windows "
                       "change at once."),
            model=Gtk.StringList.new([_(label) for label in ANDROID_SIZE_LABELS]),
        )
        self.android_size.connect("notify::selected", self._android_size_changed)
        self.android_settings.add(self.android_size)
        self.android_size_row = Adw.ActionRow(title=_("Storage used"))
        self.android_size_label = Gtk.Label(css_classes=["dim-label"])
        self.android_size_row.add_suffix(self.android_size_label)
        self.android_settings.add(self.android_size_row)

    # -- state -------------------------------------------------------------------

    def _refresh(self):
        self._refresh_x86()
        self._refresh_android()
        self._set_sensitive(not self.busy)
        refresh = getattr(self.window, "refresh_android_apps_page", None)
        if refresh:
            refresh()

    def _refresh_android(self):
        status = subsystems.android_status()
        self.syncing = True
        try:
            if not status.supported:
                self.android_state.set_subtitle(_("Not available on this device"))
                for widget in (self.android_button, self.android_enabled, self.android_settings):
                    widget.set_visible(False)
                return
            self.android_button.set_visible(True)
            if status.installed:
                if not status.owner:
                    state = _("Installed for another user")
                elif status.enabled:
                    state = _("Installed and on")
                else:
                    state = _("Installed, turned off")
                self.android_state.set_subtitle(state)
                self.android_button.set_label(_("Uninstall"))
                self.android_button.remove_css_class("suggested-action")
                self.android_button.add_css_class("destructive-action")
            else:
                self.android_state.set_subtitle(_("Not installed · about 900 MB to download"))
                self.android_button.set_label(_("Install"))
                self.android_button.remove_css_class("destructive-action")
                self.android_button.add_css_class("suggested-action")
            self.android_enabled.set_visible(status.installed)
            self.android_enabled.set_active(status.enabled and status.owner)
            self.android_settings.set_visible(status.installed)
            self.gapps.set_active(status.gapps)
            self.autostart.set_active(status.autostart)
            self.alarms.set_active(status.alarm_wakes)
            densities = subsystems.ANDROID_DENSITIES
            self.android_size.set_selected(min(range(len(densities)),
                                               key=lambda i: abs(densities[i] - status.density)))
            self.android_size_label.set_label(subsystems.human_size(status.size))
        finally:
            self.syncing = False

    def _refresh_x86(self):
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

    def _set_sensitive(self, sensitive):
        for widget in (self.x86_button, self.x86_enabled, self.ordering, self.graphics,
                       self.android_button, self.android_enabled, self.gapps, self.autostart,
                       self.alarms):
            widget.set_sensitive(sensitive)
        if sensitive:
            self.x86_spinner.set_visible(False)
            self.android_spinner.set_visible(False)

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
                              _("x86 support could not be removed"), self.x86_state)
            dialog.connect("response", response)
            dialog.present(self.window)
            return
        self._run(["install", subsystems.X86],
                  _("Downloading and installing x86 support. This can take several minutes."),
                  _("x86 support could not be installed"), self.x86_state)

    def _x86_enabled_changed(self, row, _param):
        if self.syncing or self.busy:
            return
        command = "enable" if row.get_active() else "disable"
        self._run([command, subsystems.X86], None, _("x86 support could not be changed"),
                  self.x86_state)

    def _x86_settings_changed(self, _row, _param):
        if self.syncing or self.busy:
            return
        ordering = ORDERING_CHOICES[self.ordering.get_selected()]
        graphics = GRAPHICS_CHOICES[self.graphics.get_selected()]
        self._run(["configure", subsystems.X86, ordering, graphics], None,
                  _("x86 settings could not be saved"), self.x86_state)

    # -- Android actions ---------------------------------------------------------

    def _android_install_clicked(self, _button):
        status = subsystems.android_status()
        if status.installed:
            dialog = Adw.AlertDialog(
                heading=_("Uninstall Android apps?"),
                body=_("Android and its apps will be removed. Android's storage (apps, "
                       "their data and accounts) is kept for a later installation unless "
                       "you erase it too."),
            )
            dialog.add_response("cancel", _("Cancel"))
            dialog.add_response("keep", _("Uninstall"))
            dialog.add_response("erase", _("Uninstall and Erase"))
            dialog.set_response_appearance("keep", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_response_appearance("erase", Adw.ResponseAppearance.DESTRUCTIVE)

            def response(_dialog, answer):
                if answer in ("keep", "erase"):
                    self._run(["uninstall", subsystems.ANDROID]
                              + (["--erase-data"] if answer == "erase" else []),
                              _("Removing Android apps…"),
                              _("Android apps could not be removed"), self.android_state)
            dialog.connect("response", response)
            dialog.present(self.window)
            return
        dialog = Adw.AlertDialog(
            heading=_("Install Android apps?"),
            body=_("About 900 MB is downloaded. Google services (Play Store) can only be "
                   "added before Android first starts: include them now?"),
        )
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("plain", _("Without Google"))
        dialog.add_response("gapps", _("With Google"))
        dialog.set_response_appearance("gapps", Adw.ResponseAppearance.SUGGESTED)

        def answered(_dialog, answer):
            if answer in ("plain", "gapps"):
                self._run(["install", subsystems.ANDROID]
                          + (["--gapps"] if answer == "gapps" else []),
                          _("Downloading and installing Android. This can take several minutes."),
                          _("Android apps could not be installed"), self.android_state)
        dialog.connect("response", answered)
        dialog.present(self.window)

    def _android_enabled_changed(self, row, _param):
        if self.syncing or self.busy:
            return
        command = "enable" if row.get_active() else "disable"
        self._run([command, subsystems.ANDROID], None,
                  _("Android apps could not be changed"), self.android_state)

    def _gapps_changed(self, row, _param):
        if self.syncing or self.busy:
            return
        on = row.get_active()
        arguments = ["gapps", subsystems.ANDROID, "on" if on else "off"]

        def fresh_needed():
            dialog = Adw.AlertDialog(
                heading=_("Start Android over?"),
                body=_("Android has already been used, and Google services can only be "
                       "changed on empty storage. Android starts over: its current apps, "
                       "data and accounts are set aside (kept on disk, not deleted)."),
            )
            dialog.add_response("cancel", _("Cancel"))
            dialog.add_response("go", _("Start Over"))
            dialog.set_response_appearance("go", Adw.ResponseAppearance.DESTRUCTIVE)

            def answered(_dialog, answer):
                if answer == "go":
                    self._run(arguments + ["--fresh-storage"], working,
                              _("Google services could not be changed"), self.android_state)
                else:
                    self._refresh()
            dialog.connect("response", answered)
            dialog.present(self.window)

        working = (_("Adding Google services…") if on else _("Removing Google services…"))
        self._run(arguments, working, _("Google services could not be changed"),
                  self.android_state, on_status={4: fresh_needed})

    def _autostart_changed(self, row, _param):
        if self.syncing or self.busy:
            return
        try:
            subsystems.set_android_autostart(row.get_active())
        except Exception as error:  # noqa: BLE001 - shown to the user
            self._done(False, str(error), _("Android apps could not be changed"))

    def _android_size_changed(self, row, _param):
        if self.syncing:
            return
        try:
            subsystems.set_android_density(subsystems.ANDROID_DENSITIES[row.get_selected()])
        except (OSError, ValueError) as error:
            self._done(False, str(error), _("Android apps could not be changed"))

    def _alarms_changed(self, row, _param):
        if self.syncing or self.busy:
            return
        self._run(["alarms", subsystems.ANDROID, "on" if row.get_active() else "off"], None,
                  _("Android apps could not be changed"), self.android_state)

    # -- running the helper ------------------------------------------------------

    def _run(self, arguments, working, failure, state_row, on_status=None):
        self.busy = True
        self._set_sensitive(False)
        spinner = self.android_spinner if state_row is self.android_state else self.x86_spinner
        spinner.set_visible(True)
        if working:
            state_row.set_subtitle(working)
        try:
            process = Gio.Subprocess.new(["pkexec", subsystems.HELPER, *arguments],
                                         Gio.SubprocessFlags.STDERR_PIPE
                                         | Gio.SubprocessFlags.STDOUT_SILENCE)
        except GLib.Error as error:
            self._done(False, error.message, failure)
            return
        process.communicate_utf8_async(None, None, self._finished, (failure, on_status or {}))

    def _finished(self, process, result, data):
        failure, on_status = data
        try:
            _ok, _out, err = process.communicate_utf8_finish(result)
        except GLib.Error as error:
            self._done(False, error.message, failure)
            return
        status = process.get_exit_status() if process.get_if_exited() else -1
        if status in on_status:
            self.busy = False
            self._refresh()
            on_status[status]()
            return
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
