# SPDX-License-Identifier: MIT
"""The bug report dialog: choose areas, watch it build, open the zip's folder."""
from gi.repository import Adw, Gio, GLib, Gtk

from . import bug_report
from .i18n import _


class BugReportDialog(Adw.Dialog):
    def __init__(self):
        super().__init__(title=_("Bug report"), content_width=480, content_height=640)
        self.process = None
        self.result_path = None
        self.updating = False

        self.view = Adw.ToolbarView()
        self.view.add_top_bar(Adw.HeaderBar())
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.view.set_content(self.stack)
        self.set_child(self.view)

        # -- choose --------------------------------------------------------
        page = Adw.PreferencesPage()
        intro = Adw.PreferencesGroup(
            description=_("Choose what to record. Package versions are always included. "
                          "Wi-Fi network names, hardware addresses, your user name and the "
                          "tablet's serial number are replaced before anything is saved. "
                          "The zip is saved in your home folder."))
        page.add(intro)
        group = Adw.PreferencesGroup()
        self.all_check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
        all_row = Adw.ActionRow(title=_("Record everything"), activatable_widget=self.all_check)
        all_row.add_prefix(self.all_check)
        self.all_check.connect("toggled", self._all_toggled)
        group.add(all_row)
        page.add(group)

        areas = Adw.PreferencesGroup()
        self.checks = {}
        for area, title in bug_report.AREAS.items():
            check = Gtk.CheckButton(valign=Gtk.Align.CENTER)
            row = Adw.ActionRow(title=_(title), subtitle=_(bug_report.DETAILS[area]),
                                activatable_widget=check, use_markup=False)
            row.add_prefix(check)
            check.connect("toggled", self._one_toggled)
            self.checks[area] = check
            areas.add(row)
        page.add(areas)

        self.create_button = Gtk.Button(label=_("Create bug report"), sensitive=False,
                                        css_classes=["suggested-action", "pill"],
                                        halign=Gtk.Align.CENTER, margin_top=6, margin_bottom=12)
        self.create_button.connect("clicked", self._start)
        buttons = Adw.PreferencesGroup()
        buttons.add(self.create_button)
        page.add(buttons)
        self.stack.add_named(page, "choose")

        # -- working and done -----------------------------------------------
        self.status = Adw.StatusPage(icon_name="document-save-symbolic", title=_("Recording…"))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      halign=Gtk.Align.CENTER, width_request=320)
        self.progress = Gtk.ProgressBar(show_text=False)
        box.append(self.progress)
        self.step = Gtk.Label(css_classes=["dim-label", "caption"], ellipsize=3)
        box.append(self.step)
        self.open_button = Gtk.Button(label=_("Show in Files"), visible=False,
                                      css_classes=["suggested-action", "pill"], halign=Gtk.Align.CENTER)
        self.open_button.connect("clicked", self._open_folder)
        box.append(self.open_button)
        self.status.set_child(box)
        self.stack.add_named(self.status, "working")
        self.connect("closed", self._closed)

    # -- choosing ------------------------------------------------------------

    def _all_toggled(self, check):
        if self.updating:
            return
        self.updating = True
        for one in self.checks.values():
            one.set_active(check.get_active())
        self.updating = False
        self._sync()

    def _one_toggled(self, _check):
        if self.updating:
            return
        self.updating = True
        self.all_check.set_active(all(c.get_active() for c in self.checks.values()))
        self.updating = False
        self._sync()

    def _sync(self):
        self.create_button.set_sensitive(any(c.get_active() for c in self.checks.values()))

    # -- building ------------------------------------------------------------

    def _start(self, _button):
        areas = [area for area, check in self.checks.items() if check.get_active()]
        self.stack.set_visible_child_name("working")
        self.set_can_close(False)
        try:
            self.process = Gio.Subprocess.new(
                ["pkexec", str(bug_report.HELPER), *areas],
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE)
        except GLib.Error as error:
            self._failed(error.message)
            return
        self.lines = Gio.DataInputStream.new(self.process.get_stdout_pipe())
        self.errors = Gio.DataInputStream.new(self.process.get_stderr_pipe())
        self.error_text = []
        self.lines.read_line_async(GLib.PRIORITY_DEFAULT, None, self._line)
        self.errors.read_line_async(GLib.PRIORITY_DEFAULT, None, self._error_line)

    def _error_line(self, stream, result):
        try:
            line, _length = stream.read_line_finish_utf8(result)
        except GLib.Error:
            line = None
        if line is not None:
            self.error_text.append(line)
            stream.read_line_async(GLib.PRIORITY_DEFAULT, None, self._error_line)

    def _line(self, stream, result):
        try:
            line, _length = stream.read_line_finish_utf8(result)
        except GLib.Error:
            line = None
        if line is None:
            self.process.wait_async(None, self._exited)
            return
        step = bug_report.parse_progress(line)
        if step:
            done, total, label = step
            self.progress.set_fraction(done / max(total, 1))
            self.step.set_label(label)
        elif line.startswith("zip "):
            self.result_path = line[4:]
        stream.read_line_async(GLib.PRIORITY_DEFAULT, None, self._line)

    def _exited(self, process, result):
        try:
            process.wait_finish(result)
        except GLib.Error:
            pass
        self.set_can_close(True)
        if process.get_successful() and self.result_path:
            self.status.set_icon_name("object-select-symbolic")
            self.status.set_title(_("Bug report saved"))
            self.status.set_description(GLib.path_get_basename(self.result_path))
            self.progress.set_visible(False)
            self.step.set_label(_("Check it before you share it: logs can still mention "
                                  "files or programs you used."))
            self.step.set_wrap(True)
            self.step.set_ellipsize(0)
            self.open_button.set_visible(True)
        else:
            # pkexec reports a dismissed authentication with 126.
            self._failed("\n".join(self.error_text[-5:]) or _("No bug report was made."))
        self.process = None

    def _failed(self, message):
        self.set_can_close(True)
        self.status.set_icon_name("dialog-error-symbolic")
        self.status.set_title(_("The bug report could not be made"))
        self.status.set_description(GLib.markup_escape_text(message))
        self.progress.set_visible(False)
        self.step.set_label("")

    def _open_folder(self, _button):
        launcher = Gtk.FileLauncher.new(Gio.File.new_for_path(self.result_path))
        launcher.open_containing_folder(self.get_root(), None, None)

    def _closed(self, *_args):
        if self.process is not None:
            self.process.force_exit()
