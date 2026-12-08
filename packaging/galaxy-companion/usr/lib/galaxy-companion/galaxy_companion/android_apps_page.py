# SPDX-License-Identifier: MIT
"""Android apps page: the apps installed in the Android subsystem, managed
as Android's own app settings do: open, force stop, storage and clearing
data, runtime permissions, uninstall, and Android's own app info screen.

Shown while the Android subsystem is installed and on (window.py hides the
page otherwise).  Every Android call blocks (adb), so it runs in a thread and
the page updates when it returns.  See android_apps.py.
"""
import threading

from gi.repository import Adw, GLib, Gtk

from . import android_apps
from .i18n import _


def in_thread(work, done, *arguments):
    """Run work(*arguments) in a thread; done(result, error) in the main loop."""
    def target():
        try:
            result, error = work(*arguments), None
        except android_apps.AndroidError as failure:
            result, error = None, str(failure)
        GLib.idle_add(lambda: done(result, error) and False)
    threading.Thread(target=target, daemon=True).start()


def size_text(size):
    if size < 0:
        return _("Unknown")
    return GLib.format_size(size)


class AndroidAppsPage(Adw.PreferencesPage):
    def __init__(self, window):
        super().__init__(margin_top=18, margin_bottom=18)
        self.window = window
        self.rows = []
        self.loading = False

        state = Adw.PreferencesGroup()
        self.add(state)
        self.state_row = Adw.ActionRow(title=_("Android"))
        self.state_row.add_prefix(Gtk.Image(icon_name="phone-symbolic"))
        self.spinner = Adw.Spinner(visible=False)
        self.state_row.add_suffix(self.spinner)
        self.start_button = Gtk.Button(valign=Gtk.Align.CENTER)
        self.start_button.connect("clicked", self._start_clicked)
        self.state_row.add_suffix(self.start_button)
        state.add(self.state_row)

        self.apps_group = Adw.PreferencesGroup(
            title=_("Apps"),
            description=_("Open an Android app from the app grid, or an APK file to install one."),
        )
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", valign=Gtk.Align.CENTER,
                             tooltip_text=_("Refresh"), css_classes=["flat"])
        refresh.connect("clicked", lambda *_a: self.refresh())
        self.apps_group.set_header_suffix(refresh)
        self.add(self.apps_group)
        self.system_row = Adw.SwitchRow(title=_("Show system apps"))
        self.system_row.connect("notify::active", lambda *_a: self.refresh())
        self.apps_group.add(self.system_row)
        self.placeholder = Adw.ActionRow(title=_("Start Android to see its apps"))
        self.apps_group.add(self.placeholder)

        self.connect("map", lambda *_a: self.refresh())

    # -- state -------------------------------------------------------------------

    def refresh(self):
        if self.loading:
            return
        running = android_apps.running()
        self.state_row.set_subtitle(_("Running") if running else _("Stopped"))
        self.start_button.set_label(_("Stop") if running else _("Start"))
        self.start_button.set_sensitive(True)
        self._clear_rows()
        self.placeholder.set_visible(not running)
        self.placeholder.set_title(_("Start Android to see its apps"))
        if not running:
            return
        self.loading = True
        self.spinner.set_visible(True)
        in_thread(android_apps.apps, self._apps_loaded, self.system_row.get_active())

    def _clear_rows(self):
        for row in self.rows:
            self.apps_group.remove(row)
        self.rows = []

    def _apps_loaded(self, apps, error):
        self.loading = False
        self.spinner.set_visible(False)
        self._clear_rows()
        if error:
            self.placeholder.set_title(_("Android did not answer: {error}").format(error=error))
            self.placeholder.set_visible(True)
            return
        if not apps:
            self.placeholder.set_title(_("No apps installed yet"))
            self.placeholder.set_visible(True)
            return
        self.placeholder.set_visible(False)
        for app in apps:
            row = Adw.ActionRow(title=GLib.markup_escape_text(app.label or app.package),
                                subtitle=app.package, activatable=True)
            icon = Gtk.Image(icon_name=app.icon or "application-x-executable-symbolic",
                             pixel_size=32)
            row.add_prefix(icon)
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _row, a=app: AppDialog(self, a).present(self.window))
            self.apps_group.add(row)
            self.rows.append(row)

    # -- Android itself ----------------------------------------------------------

    def _start_clicked(self, button):
        running = android_apps.running()
        button.set_sensitive(False)
        self.spinner.set_visible(True)
        self.state_row.set_subtitle(_("Stopping…") if running else _("Starting Android…"))
        in_thread(android_apps.stop if running else android_apps.start, self._started)

    def _started(self, _result, error):
        self.spinner.set_visible(False)
        if error:
            self.show_error(_("Android could not be started or stopped"), error)
        self.refresh()

    def show_error(self, heading, message):
        dialog = Adw.AlertDialog(heading=heading, body=message or "")
        dialog.add_response("close", _("Close"))
        dialog.present(self.window)


class AppDialog(Adw.Dialog):
    """One app, as Android's app info screen."""

    def __init__(self, page, app):
        super().__init__(title=app.label or app.package, content_width=460, content_height=640)
        self.page = page
        self.app = app
        self.syncing = False

        content = Adw.PreferencesPage()
        toolbar = Adw.ToolbarView(content=content)
        toolbar.add_top_bar(Adw.HeaderBar())
        self.set_child(toolbar)

        header = Adw.PreferencesGroup()
        content.add(header)
        self.info_row = Adw.ActionRow(title=GLib.markup_escape_text(app.label or app.package),
                                      subtitle=app.package)
        self.info_row.add_prefix(Gtk.Image(icon_name=app.icon or "application-x-executable-symbolic",
                                           pixel_size=48))
        header.add(self.info_row)
        buttons = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER, margin_top=12)
        for label, handler, style in ((_("Open"), self._open, "suggested-action"),
                                      (_("Force Stop"), self._force_stop, None),
                                      (_("Uninstall"), self._uninstall, "destructive-action")):
            button = Gtk.Button(label=label, css_classes=["pill"] + ([style] if style else []))
            button.connect("clicked", handler)
            if label == _("Uninstall") and app.system:
                button.set_visible(False)
            buttons.append(button)
        header.add(buttons)

        storage = Adw.PreferencesGroup(title=_("Storage"))
        content.add(storage)
        self.code_row = Adw.ActionRow(title=_("App size"))
        self.data_row = Adw.ActionRow(title=_("User data"))
        self.cache_row = Adw.ActionRow(title=_("Cache"))
        self.size_labels = {}
        for row in (self.code_row, self.data_row, self.cache_row):
            label = Gtk.Label(label="…", css_classes=["dim-label"])
            row.add_suffix(label)
            self.size_labels[row] = label
            storage.add(row)
        clear = Adw.ButtonRow(title=_("Clear Data…"))
        clear.add_css_class("destructive-action")
        clear.connect("activated", self._clear_data)
        storage.add(clear)

        self.permissions = Adw.PreferencesGroup(
            title=_("Permissions"),
            description=_("Permissions the app asks for while it runs."))
        content.add(self.permissions)
        self.no_permissions = Adw.ActionRow(title=_("Loading…"))
        self.permissions.add(self.no_permissions)

        more = Adw.PreferencesGroup()
        content.add(more)
        settings = Adw.ButtonRow(title=_("Open in Android Settings"),
                                 end_icon_name="adw-external-link-symbolic")
        settings.connect("activated", lambda *_a: in_thread(android_apps.open_settings,
                                                            self._acted, app.package))
        more.add(settings)

        in_thread(android_apps.details, self._details_loaded, app.package)

    def _details_loaded(self, details, error):
        if error:
            self.no_permissions.set_title(error)
            return
        if details.version:
            self.info_row.set_subtitle(_("{package} · version {version}").format(
                package=self.app.package, version=details.version))
        self.size_labels[self.code_row].set_label(size_text(details.code_size))
        self.size_labels[self.data_row].set_label(size_text(details.data_size))
        self.size_labels[self.cache_row].set_label(size_text(details.cache_size))
        if not details.permissions:
            self.no_permissions.set_title(_("No permissions"))
            return
        self.permissions.remove(self.no_permissions)
        self.syncing = True
        for permission in details.permissions:
            row = Adw.SwitchRow(title=permission.short.replace("_", " ").capitalize(),
                                subtitle=permission.name, active=permission.granted,
                                sensitive=not permission.fixed)
            row.connect("notify::active", self._permission_changed, permission.name)
            self.permissions.add(row)
        self.syncing = False

    def _permission_changed(self, row, _param, name):
        if self.syncing:
            return
        in_thread(android_apps.set_permission, self._acted, self.app.package, name, row.get_active())

    def _acted(self, _result, error):
        if error:
            self.page.show_error(_("Android refused the change"), error)

    def _open(self, _button):
        in_thread(android_apps.launch, self._acted, self.app.package)

    def _force_stop(self, _button):
        in_thread(android_apps.force_stop, self._acted, self.app.package)

    def _confirm(self, heading, body, label, action):
        dialog = Adw.AlertDialog(heading=heading, body=body)
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("go", label)
        dialog.set_response_appearance("go", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", lambda _d, answer: answer == "go" and action())
        dialog.present(self)

    def _clear_data(self, _row):
        def clear():
            in_thread(android_apps.clear_data, self._cleared, self.app.package)
        self._confirm(_("Clear app data?"),
                      _("All of this app's files, settings and accounts will be deleted."),
                      _("Clear"), clear)

    def _cleared(self, _result, error):
        self._acted(None, error)
        in_thread(android_apps.details, self._sizes_loaded, self.app.package)

    def _sizes_loaded(self, details, error):
        if not error:
            self.size_labels[self.data_row].set_label(size_text(details.data_size))
            self.size_labels[self.cache_row].set_label(size_text(details.cache_size))

    def _uninstall(self, _button):
        def uninstall():
            in_thread(android_apps.uninstall, self._uninstalled, self.app.package)
        self._confirm(_("Uninstall {name}?").format(name=self.app.label or self.app.package),
                      _("The app and all of its data will be removed."), _("Uninstall"), uninstall)

    def _uninstalled(self, _result, error):
        if error:
            self.page.show_error(_("The app could not be uninstalled"), error)
            return
        self.close()
        self.page.refresh()
