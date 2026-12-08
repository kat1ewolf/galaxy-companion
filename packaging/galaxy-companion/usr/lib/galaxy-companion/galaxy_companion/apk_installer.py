# SPDX-License-Identifier: MIT
"""Opening an APK file: install it into the Android subsystem.

The default handler for application/vnd.android.package-archive
(galaxy-companion-install-apk.desktop).  With Android apps installed and on,
the APK goes straight to Droidloom, which shows the progress and the result
as a notification, starting Android first when needed.  Otherwise a dialog
offers to install the Android subsystem (or turn it on) first, and then
installs the APK.
"""
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, GLib, Gtk  # noqa: E402

from . import android_apps, subsystems  # noqa: E402
from .i18n import _  # noqa: E402

APP_ID = "io.github.agcarbajo.GalaxyCompanion.InstallApk"


def install_now(files):
    """Hand the APKs to Droidloom; it reports through notifications."""
    for path in files:
        try:
            Gio.Subprocess.new([android_apps.DROIDLOOMCTL, "install", "--notify", path],
                               Gio.SubprocessFlags.NONE)
        except GLib.Error as error:
            print(f"{path}: {error.message}", file=sys.stderr)


class Installer(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN
                         | Gio.ApplicationFlags.NON_UNIQUE)
        self.files = []
        self.window = None

    def do_open(self, files, _count, _hint):
        self.files = [f.get_path() for f in files if f.get_path()]
        self.do_activate()

    def do_activate(self):
        if not self.files:
            return
        status = subsystems.android_status()
        if status.installed and status.enabled and status.owner:
            install_now(self.files)
            return
        self.hold()
        self.window = Adw.ApplicationWindow(application=self, default_width=1, default_height=1,
                                            title=_("Install Android app"))
        name = GLib.path_get_basename(self.files[0])
        if not status.supported:
            dialog = Adw.AlertDialog(heading=_("Android apps cannot run here"),
                                     body=_("This device cannot run the Android subsystem."))
            dialog.add_response("close", _("Close"))
        elif not status.installed:
            dialog = Adw.AlertDialog(
                heading=_("Install Android apps?"),
                body=_("{name} is an Android app. To open it, the Android subsystem needs to be "
                       "installed first ({size} to download). You can remove it again from "
                       "Galaxy Companion.").format(name=name, size=_("about 900 MB")))
            dialog.add_response("cancel", _("Cancel"))
            dialog.add_response("go", _("Install"))
            dialog.set_response_appearance("go", Adw.ResponseAppearance.SUGGESTED)
            self.command = ["install", subsystems.ANDROID]
        else:
            dialog = Adw.AlertDialog(
                heading=_("Turn on Android apps?"),
                body=_("{name} is an Android app, and Android apps are turned off.").format(name=name))
            dialog.add_response("cancel", _("Cancel"))
            dialog.add_response("go", _("Turn On"))
            dialog.set_response_appearance("go", Adw.ResponseAppearance.SUGGESTED)
            self.command = ["enable", subsystems.ANDROID]
        dialog.connect("response", self._response)
        self.window.present()
        dialog.present(self.window)

    def _response(self, _dialog, answer):
        if answer != "go":
            self._quit()
            return
        progress = Adw.AlertDialog(heading=_("Setting up Android apps…"),
                                   body=_("This can take several minutes."))
        progress.set_extra_child(Adw.Spinner(height_request=32))
        progress.present(self.window)
        self.progress = progress
        try:
            process = Gio.Subprocess.new(["pkexec", subsystems.HELPER, *self.command],
                                         Gio.SubprocessFlags.STDERR_PIPE
                                         | Gio.SubprocessFlags.STDOUT_SILENCE)
        except GLib.Error as error:
            self._failed(error.message)
            return
        process.communicate_utf8_async(None, None, self._finished)

    def _finished(self, process, result):
        try:
            _ok, _out, err = process.communicate_utf8_finish(result)
        except GLib.Error as error:
            self._failed(error.message)
            return
        self.progress.force_close()
        if process.get_successful():
            install_now(self.files)
            self._quit()
        elif process.get_exit_status() in (126, 127):  # authentication dismissed
            self._quit()
        else:
            self._failed((err or "").strip())

    def _failed(self, message):
        dialog = Adw.AlertDialog(heading=_("Android apps could not be set up"), body=message)
        dialog.add_response("close", _("Close"))
        dialog.connect("response", lambda *_a: self._quit())
        dialog.present(self.window)

    def _quit(self):
        if self.window is not None:
            self.window.close()
        self.release()


def main(argv):
    return Installer().run(argv)
