# SPDX-License-Identifier: MIT
"""Developer settings: USB and wireless debugging over adb, and the sleep mode.

Debugging is shown when the profile lists `adb` and the port ships its adbd.
Laid out like Android's Developer options: the two switches, each confirmed
once when turned on, and "Revoke USB debugging authorisations".

Sleep is shown when the profile lists `sleep-mode` and the kernel offers both
light and deep sleep: one switch, confirmed when turned on, that lets the
tablet use deep sleep (see sleep_mode.py for why it is off).

Speaker protection is shown where the port ships its service: whether the
amplifiers' DSP protection runs with this tablet's factory calibration, or
why not (speaker_protection.py).  Read-only.

Display shows the panel's current refresh rate (and its DDIC drive), where
the kernel publishes it.  Fingerprint shows which optical data the reader
uses, can hide the generic-data warning and put the generic file back
(fingerprint_calibration.py).  Bug report opens bug_report_ui's dialog.
"""
import glob
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from . import adb, bug_report, fingerprint_calibration, sleep_mode, speaker_protection
from .i18n import _

REFRESH_SECONDS = 5
PANEL_REFRESH = "/sys/class/backlight/*/panel_refresh"
SOURCES = {"generic": "Generic (from another S9+)", "android": "This tablet's, from Android",
           "file": "This tablet's, from a file", "efs": "This tablet's, from EFS",
           "unknown": "Not provisioned yet"}


def panel_refresh_path():
    found = sorted(glob.glob(PANEL_REFRESH))
    return Path(found[0]) if found else None


def has_extras():
    """Whether the page has something to show besides debugging, sleep and speakers."""
    return (panel_refresh_path() is not None or fingerprint_calibration.available()
            or bug_report.available())


class DeveloperPage(Adw.PreferencesPage):
    def __init__(self, window, debugging=True, sleep=False, speakers=False):
        super().__init__()
        self.window = window
        self.set_margin_top(18)
        self.set_margin_bottom(18)
        self.user = adb.current_user()
        self.applying = False
        self.debugging = debugging
        self.sleep = sleep
        self.speakers = speakers
        if debugging:
            self.add(self._debugging_group())
        if sleep:
            self.add(self._sleep_group())
        if speakers:
            self.add(self._speakers_group())
        self.panel = panel_refresh_path()
        if self.panel is not None:
            self.add(self._display_group())
        self.fingerprint = fingerprint_calibration.available()
        if self.fingerprint:
            self.add(self._fingerprint_group())
        if bug_report.available():
            self.add(self._bug_report_group())
        self.rate_timer = 0
        self._refresh()
        self.connect("map", self._mapped)
        self.connect("unmap", self._unmapped)
        self.timer = 0

    # -- layout --------------------------------------------------------------

    def _debugging_group(self):
        group = Adw.PreferencesGroup(
            title=_("Debugging"),
            description=_("A computer with adb can open a shell, copy files and install "
                          "software as you. Each computer has to be allowed on this screen "
                          "first."))
        self.usb_row = Adw.SwitchRow(title=_("USB debugging"),
                                     subtitle=_("Debug mode when USB is connected"))
        self.usb_row.add_prefix(Gtk.Image(icon_name="drive-removable-media-symbolic"))
        self.usb_row.set_sensitive(adb.usb_supported())
        self.usb_row.connect("notify::active", self._switched)
        group.add(self.usb_row)

        self.revoke_row = Adw.ActionRow(title=_("Revoke USB debugging authorisations"),
                                        activatable=True)
        self.revoke_row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.revoke_row.connect("activated", self._revoke)
        group.add(self.revoke_row)

        self.wireless_row = Adw.SwitchRow(title=_("Wireless debugging"),
                                          subtitle=_("Debug mode when Wi-Fi is connected"))
        self.wireless_row.add_prefix(Gtk.Image(icon_name="network-wireless-symbolic"))
        self.wireless_row.connect("notify::active", self._switched)
        group.add(self.wireless_row)

        # Plain text: the title is not markup, and "&" would be an entity.
        self.address_row = Adw.ActionRow(title=_("IP address & port"), use_markup=False)
        self.address_label = Gtk.Label(css_classes=["dim-label", "monospace"],
                                       selectable=True, xalign=1)
        self.address_row.add_suffix(self.address_label)
        group.add(self.address_row)

        self.state_row = Adw.ActionRow(title=_("adb daemon"))
        self.state_label = Gtk.Label(css_classes=["dim-label"], xalign=1)
        self.state_row.add_suffix(self.state_label)
        group.add(self.state_row)
        return group

    def _sleep_group(self):
        group = Adw.PreferencesGroup(
            title=_("Sleep"),
            description=_("This tablet uses light sleep. Deep sleep saves no more battery "
                          "here and has failed to wake, so it is for debugging only."))
        self.deep_row = Adw.SwitchRow(title=_("Deep sleep"),
                                      subtitle=_("Use deep sleep instead of light sleep"))
        self.deep_row.add_prefix(Gtk.Image(icon_name="weather-clear-night-symbolic"))
        self.deep_row.connect("notify::active", self._deep_switched)
        group.add(self.deep_row)

        self.sleep_state_row = Adw.ActionRow(title=_("Sleep mode in use"))
        self.sleep_state_label = Gtk.Label(css_classes=["dim-label"], xalign=1)
        self.sleep_state_row.add_suffix(self.sleep_state_label)
        group.add(self.sleep_state_row)
        return group

    def _speakers_group(self):
        group = Adw.PreferencesGroup(
            title=_("Speaker protection"),
            description=_("The amplifiers' DSP protection, which keeps the speakers within "
                          "safe temperature and movement using this tablet's factory "
                          "calibration."))
        self.speaker_state_row = Adw.ActionRow(title=_("Calibration"), use_markup=False)
        self.speaker_state_row.add_prefix(Gtk.Image(icon_name="audio-speakers-symbolic"))
        self.speaker_state_label = Gtk.Label(css_classes=["dim-label"], valign=Gtk.Align.CENTER)
        self.speaker_state_row.add_suffix(self.speaker_state_label)
        group.add(self.speaker_state_row)
        self.speaker_rows = {}
        for amp, title in zip(speaker_protection.AMPS,
                              (_("Rear left speaker"), _("Front left speaker"),
                               _("Rear right speaker"), _("Front right speaker"))):
            row = Adw.ActionRow(title=title, use_markup=False)
            label = Gtk.Label(css_classes=["dim-label", "numeric"], valign=Gtk.Align.CENTER)
            row.add_suffix(label)
            self.speaker_rows[amp] = (row, label)
            group.add(row)
        return group

    def _display_group(self):
        group = Adw.PreferencesGroup(title=_("Display"))
        self.rate_row = Adw.ActionRow(title=_("Current refresh rate"), use_markup=False)
        self.rate_row.add_prefix(Gtk.Image(icon_name="video-display-symbolic"))
        self.rate_label = Gtk.Label(css_classes=["dim-label", "numeric"], valign=Gtk.Align.CENTER)
        self.rate_row.add_suffix(self.rate_label)
        group.add(self.rate_row)
        return group

    def _fingerprint_group(self):
        group = Adw.PreferencesGroup(
            title=_("Fingerprint"),
            description=_("The reader's optical data (egoptbds.dat). This tablet's own "
                          "comes from Android or from a file on the Fingerprint page."))
        self.fp_source_row = Adw.ActionRow(title=_("Optical data in use"), use_markup=False)
        self.fp_source_row.add_prefix(Gtk.Image(icon_name="auth-fingerprint-symbolic"))
        self.fp_source_label = Gtk.Label(css_classes=["dim-label"], valign=Gtk.Align.CENTER,
                                         wrap=True, xalign=1)
        self.fp_source_row.add_suffix(self.fp_source_label)
        group.add(self.fp_source_row)

        hide = Adw.SwitchRow(title=_("Hide the generic data warning"),
                             subtitle=_("Do not warn on the Fingerprint page while the generic file is in use"))
        settings = Gio.Settings.new("io.github.agcarbajo.GalaxyCompanion")
        settings.bind(fingerprint_calibration.SETTING, hide, "active",
                      Gio.SettingsBindFlags.DEFAULT | Gio.SettingsBindFlags.INVERT_BOOLEAN)
        group.add(hide)

        self.fp_reset_row = Adw.ActionRow(title=_("Reset to the generic data"),
                                          subtitle=_("Replace this tablet's file with the generic one"),
                                          activatable=True)
        self.fp_reset_row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.fp_reset_row.connect("activated", self._fp_reset)
        group.add(self.fp_reset_row)
        return group

    def _bug_report_group(self):
        group = Adw.PreferencesGroup(title=_("Bug report"))
        row = Adw.ActionRow(title=_("Create a bug report"),
                            subtitle=_("Collect logs into a zip in your home folder"),
                            activatable=True)
        row.add_prefix(Gtk.Image(icon_name="dialog-warning-symbolic"))
        row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        row.connect("activated", self._bug_report)
        group.add(row)
        return group

    def _bug_report(self, _row):
        from .bug_report_ui import BugReportDialog
        BugReportDialog().present(self.window)

    def _fp_reset(self, _row):
        dialog = Adw.AlertDialog(
            heading=_("Use the generic fingerprint data?"),
            body=_("This tablet's own file is removed. Android's is copied again the next "
                   "time you ask the dual-boot app to, or choose a file on the Fingerprint page."))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("reset", _("Reset"))
        dialog.set_response_appearance("reset", Adw.ResponseAppearance.DESTRUCTIVE)

        def response(_dialog, answer):
            if answer == "reset":
                self._run_helper(str(fingerprint_calibration.HELPER), ["reset"],
                                 _("The fingerprint data could not be reset"))
        dialog.connect("response", response)
        dialog.present(self.window)

    def _refresh_rate(self):
        try:
            hz = self.panel.read_text().strip()
        except OSError:
            hz = ""
        drive = self.panel.with_name("panel_drive")
        try:
            drive_hz = drive.read_text().strip()
        except OSError:
            drive_hz = ""
        self.rate_label.set_label(f"{hz} Hz" if hz else _("Unknown"))
        self.rate_row.set_subtitle(_("Panel drive: {hz} Hz").format(hz=drive_hz) if drive_hz else "")
        return True

    def _refresh_fingerprint(self):
        source = fingerprint_calibration.source()
        self.fp_source_label.set_label(_(SOURCES.get(source, source)))
        self.fp_reset_row.set_sensitive(not self.applying and source in ("android", "file"))

    # -- state ---------------------------------------------------------------

    def _mapped(self, *_args):
        self._refresh()
        self.timer = GLib.timeout_add_seconds(REFRESH_SECONDS, self._refresh)
        if self.panel is not None:
            self._refresh_rate()
            self.rate_timer = GLib.timeout_add(500, self._refresh_rate)

    def _unmapped(self, *_args):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        if self.rate_timer:
            GLib.source_remove(self.rate_timer)
            self.rate_timer = 0

    def _refresh(self):
        if self.applying:
            return True
        if self.sleep:
            self._refresh_sleep()
        if self.debugging:
            self._refresh_debugging()
        if self.speakers:
            self._refresh_speakers()
        if self.fingerprint:
            self._refresh_fingerprint()
        return True

    def _refresh_speakers(self):
        status = speaker_protection.read_status()
        live = speaker_protection.read_live()
        state, detail = speaker_protection.summarise(status, live)
        label, subtitle = {
            speaker_protection.WORKING: (_("Working"), _("Applied on all four speakers")),
            speaker_protection.PENDING: (_("Loaded"), _("Confirmed once some sound has played")),
            speaker_protection.DEFAULT: (_("Not applied"),
                                         _("The firmware is using its default calibration: "
                                           "{speakers}").format(speakers=detail)),
            speaker_protection.NOT_FOUND: (_("Not found"),
                                           _("No factory calibration on this tablet; "
                                             "the speakers stay unprotected and capped")),
            speaker_protection.IMPLAUSIBLE: (_("Not plausible"),
                                             _("{detail}; the speakers stay unprotected "
                                               "and capped").format(detail=detail)),
            speaker_protection.NOT_RUNNING: (_("Not running"), detail),
        }[state]
        self.speaker_state_label.set_label(label)
        self.speaker_state_row.set_subtitle(subtitle)
        active = status is not None and status.get("state") == "active"
        for amp, (row, value) in self.speaker_rows.items():
            row.set_visible(active)
            report = live.get(amp, {})
            set_status, selected = report.get("set_status"), report.get("r_selected")
            value.set_label({2: _("Applied"), 1: _("Default"), 0: _("Not yet confirmed")}.get(
                set_status, _("Unknown")))
            row.set_subtitle(_("Resistance code {value}").format(value=selected)
                             if set_status == 2 and selected else "")

    def _refresh_sleep(self):
        self.applying = True
        self.deep_row.set_active(sleep_mode.deep_allowed())
        self.applying = False
        state = sleep_mode.in_use()
        self.sleep_state_label.set_label(
            {sleep_mode.LIGHT: _("Light sleep"), sleep_mode.DEEP: _("Deep sleep")}.get(
                state, state or _("Unknown")))

    def _refresh_debugging(self):
        settings = adb.read_settings(self.user)
        self.applying = True  # set_active below must not apply anything
        self.usb_row.set_active(settings["usb"])
        self.wireless_row.set_active(settings["tcp"])
        self.applying = False

        count = adb.approved_count(adb.keys_path(self.user))
        if count:
            self.revoke_row.set_subtitle(
                _("{count} computers always allowed").format(count=count) if count != 1
                else _("1 computer always allowed"))
        else:
            self.revoke_row.set_subtitle(_("No computer is always allowed"))

        addresses = adb.wireless_addresses() if settings["tcp"] else []
        self.address_row.set_visible(settings["tcp"])
        self.address_label.set_label(
            "\n".join(f"{address}:{adb.PORT}" for address in addresses) or _("Not connected"))

        on = settings["usb"] or settings["tcp"]
        if not on:
            self.state_label.set_label(_("Off"))
        else:
            self.state_label.set_label(_("Running") if adb.active(self.user) else _("Not running"))

    # -- changes -------------------------------------------------------------

    def _switched(self, row, _param):
        if self.applying:
            return
        if row.get_active():
            self._confirm_on(row)
        else:
            self._apply()

    def _deep_switched(self, row, _param):
        if self.applying:
            return
        if not row.get_active():
            self._run_helper(sleep_mode.HELPER, ["set", "light"], _("Sleep mode could not be changed"))
            return
        dialog = Adw.AlertDialog(
            heading=_("Use deep sleep?"),
            body=_("Deep sleep is intended for debugging only. On this tablet it saves no "
                   "battery over light sleep, and it has failed to wake: the tablet then "
                   "looks switched off until it is forced to restart, and unsaved work is "
                   "lost."))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("ok", _("OK"))
        dialog.set_response_appearance("ok", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")

        def response(_dialog, answer):
            if answer == "ok":
                self._run_helper(sleep_mode.HELPER, ["set", "deep"],
                                 _("Sleep mode could not be changed"))
            else:
                self.applying = True
                row.set_active(False)
                self.applying = False

        dialog.connect("response", response)
        dialog.present(self.window)

    def _confirm_on(self, row):
        if row is self.usb_row:
            heading = _("Allow USB debugging?")
            body = _("USB debugging is intended for development purposes only. Use it to copy "
                     "data between your computer and your device, install apps on your device "
                     "without notification, and read log data.")
        else:
            heading = _("Allow wireless debugging?")
            body = _("Wireless debugging is intended for development purposes only. While it "
                     "is on, computers on the same network can ask to connect to this device "
                     "on port {port}. Each one still has to be allowed on this screen, and the "
                     "connection is not encrypted, so use it only on a network you trust."
                     ).format(port=adb.PORT)
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("ok", _("OK"))
        dialog.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")

        def response(_dialog, answer):
            if answer == "ok":
                self._apply()
            else:
                self.applying = True
                row.set_active(False)
                self.applying = False

        dialog.connect("response", response)
        dialog.present(self.window)

    def _apply(self):
        usb, tcp = self.usb_row.get_active(), self.wireless_row.get_active()
        self._run(["set", "1" if usb else "0", "1" if tcp else "0"])

    def _revoke(self, _row):
        dialog = Adw.AlertDialog(
            heading=_("Revoke access to USB debugging from all computers you've previously "
                      "authorised?"))
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("ok", _("OK"))
        dialog.set_response_appearance("ok", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")

        def response(_dialog, answer):
            if answer != "ok":
                return
            adb.forget_keys(adb.keys_path(self.user))
            # Computers already connected keep their session until adbd restarts.
            self._run(["restart"])

        dialog.connect("response", response)
        dialog.present(self.window)

    def _run(self, arguments):
        self._run_helper(adb.HELPER, arguments, _("Debugging could not be changed"))

    def _set_sensitive(self, sensitive):
        if self.debugging:
            self.usb_row.set_sensitive(sensitive and adb.usb_supported())
            self.wireless_row.set_sensitive(sensitive)
        if self.sleep:
            self.deep_row.set_sensitive(sensitive)
        if self.fingerprint:
            self.fp_reset_row.set_sensitive(sensitive)

    def _run_helper(self, helper, arguments, failure):
        self.applying = True
        self._set_sensitive(False)
        try:
            process = Gio.Subprocess.new(["pkexec", helper, *arguments],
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
        self._done(process.get_successful(), (err or "").strip(), failure)

    def _done(self, ok, message, failure):
        self.applying = False
        self._set_sensitive(True)
        if not ok:
            # pkexec's own refusal (dismissed authentication) is code 126/127
            # with no message worth showing; anything else is the helper's.
            dialog = Adw.AlertDialog(heading=failure, body=message or "")
            dialog.add_response("close", _("Close"))
            dialog.present(self.window)
        self._refresh()
