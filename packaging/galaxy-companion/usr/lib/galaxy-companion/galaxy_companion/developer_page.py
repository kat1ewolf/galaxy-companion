# SPDX-License-Identifier: MIT
"""Developer settings: USB and wireless debugging over adb.

Shown when the profile lists `adb` and the port ships its adbd.  Laid out
like Android's Developer options: the two switches, each confirmed once when
turned on, and "Revoke USB debugging authorisations".
"""
from gi.repository import Adw, Gio, GLib, Gtk

from . import adb
from .i18n import _

REFRESH_SECONDS = 5


class DeveloperPage(Adw.PreferencesPage):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.set_margin_top(18)
        self.set_margin_bottom(18)
        self.user = adb.current_user()
        self.applying = False
        self.add(self._debugging_group())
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

    # -- state ---------------------------------------------------------------

    def _mapped(self, *_args):
        self._refresh()
        self.timer = GLib.timeout_add_seconds(REFRESH_SECONDS, self._refresh)

    def _unmapped(self, *_args):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0

    def _refresh(self):
        if self.applying:
            return True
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
        return True

    # -- changes -------------------------------------------------------------

    def _switched(self, row, _param):
        if self.applying:
            return
        if row.get_active():
            self._confirm_on(row)
        else:
            self._apply()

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
        self.applying = True
        self.usb_row.set_sensitive(False)
        self.wireless_row.set_sensitive(False)
        try:
            process = Gio.Subprocess.new(["pkexec", adb.HELPER, *arguments],
                                         Gio.SubprocessFlags.STDERR_PIPE
                                         | Gio.SubprocessFlags.STDOUT_SILENCE)
        except GLib.Error as error:
            self._done(False, error.message)
            return
        process.communicate_utf8_async(None, None, self._finished)

    def _finished(self, process, result):
        try:
            _ok, _out, err = process.communicate_utf8_finish(result)
        except GLib.Error as error:
            self._done(False, error.message)
            return
        self._done(process.get_successful(), (err or "").strip())

    def _done(self, ok, message):
        self.applying = False
        self.usb_row.set_sensitive(adb.usb_supported())
        self.wireless_row.set_sensitive(True)
        if not ok:
            # pkexec's own refusal (dismissed authentication) is code 126/127
            # with no message worth showing; anything else is the helper's.
            dialog = Adw.AlertDialog(heading=_("Debugging could not be changed"),
                                     body=message or "")
            dialog.add_response("close", _("Close"))
            dialog.present(self.window)
        self._refresh()
