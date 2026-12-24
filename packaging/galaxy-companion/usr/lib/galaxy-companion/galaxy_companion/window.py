# SPDX-License-Identifier: MIT

import os
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk, Pango

from . import VERSION
from . import battery_info
from . import boot_sets
from . import device
from . import update_bundle
from .actions import action_for, action_label, actions_for
from .battery_page import BatteryPage
from . import sensors
from .sensors_page import SensorsPage
from . import flashlight
from . import usb_data
from . import gnome
from . import idle_refresh
from . import touch_sensitivity
from .flashlight_page import FlashlightPage
from . import adb
from . import sleep_mode
from . import speaker_protection
from . import equalizer
from .sound_page import SoundPage
from .subsystems_page import SubsystemsPage
from .android_apps_page import AndroidAppsPage
from . import subsystems
from .developer_page import DeveloperPage, has_extras as developer_has_extras
from .navigation import Navigation
from .fingerprint_page import FingerprintPage
from .home_page import HomePage
from .led_page import LedPage
from . import other_page
from .update_page import UpdatePage
from . import update_monitor
from . import system_summary
from .hardware import HardwareClient
from .i18n import _, N_
from .key_selector import KeyChooser, chord_label
from .keyboard_diagnostics_ui import add_to_about as add_keyboard_diagnostics
from .spen_info_ui import PenInfoGroup, PenTestGroup
from .spen_status import remote_status_phase


GESTURES = (
    ("single-press", N_("Single press"), N_("Press and release the S Pen button")),
    ("double-press", N_("Double press"), N_("Press the button twice")),
    ("long-press", N_("Press and hold"), N_("Keep the button pressed")),
    ("swipe-up", N_("Swipe up"), N_("Hold the button and move up")),
    ("swipe-down", N_("Swipe down"), N_("Hold the button and move down")),
    ("swipe-left", N_("Swipe left"), N_("Hold the button and move left")),
    ("swipe-right", N_("Swipe right"), N_("Hold the button and move right")),
    ("circle-clockwise", N_("Clockwise circle"), N_("Draw a clockwise circle in the air")),
    ("circle-counterclockwise", N_("Counter-clockwise circle"), N_("Draw a counter-clockwise circle")),
)
KEYBOARD_HAPTIC_DURATIONS_MS = (24, 42, 66)

KEYS = (
    ("galaxy-ai", "Galaxy AI", N_("Galaxy Companion by default")),
    ("dex", "DeX", N_("Maximize or restore the current window by default")),
    ("finder", "Finder", N_("System search by default")),
    ("settings", N_("Settings"), N_("System Settings by default")),
    ("fn-f1", "Fn + F1", N_("Files by default")),
    ("fn-f2", "Fn + F2", N_("Web browser by default")),
    ("fn-f3", "Fn + F3", N_("Terminal by default")),
    ("fn-f4", "Fn + F4", N_("Applications by default")),
    ("fn-f5", "Fn + F5", N_("Overview by default")),
    ("fn-f6", "Fn + F6", N_("Home by default")),
    ("fn-f7", "Fn + F7", N_("Brightness down by default")),
    ("fn-f8", "Fn + F8", N_("Brightness up by default")),
    ("fn-f9", "Fn + F9", N_("Mute by default")),
    ("fn-f10", "Fn + F10", N_("Volume down by default")),
    ("fn-f11", "Fn + F11", N_("Volume up by default")),
)

PROJECT_URL = "https://github.com/kat1ewolf/galaxy-companion"
# The device icons ship in the package's icon directory, which is the system
# one once installed and needs adding when running from a checkout.
ICONS = Path(__file__).resolve().parents[3] / "share" / "icons"
# Room each bottom bar entry needs before its label stops fitting; below that
# the pages move to a menu.


def compatible_keyboards(profile):
    """(model, name, AI key, touchpad) for every cover this device accepts."""
    return tuple(
        (entry["model"], entry["name"], bool(entry.get("ai_key")), bool(entry.get("touchpad")))
        for entry in profile.keyboard_cover.get("models", ())
    )


def icon_label(icon_name, label, spacing=7):
    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=spacing)
    box.append(Gtk.Image(icon_name=icon_name))
    box.append(Gtk.Label(label=label))
    return box


class AppChooser(Adw.Window):
    def __init__(self, parent, current, selected):
        super().__init__(transient_for=parent, modal=True, title=_("Choose an application"))
        self.set_default_size(520, 650)
        self._selected = selected
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        search = Gtk.SearchEntry(placeholder_text=_("Search applications"))
        search.set_margin_top(12)
        search.set_margin_bottom(8)
        search.set_margin_start(12)
        search.set_margin_end(12)
        content.append(search)

        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.listbox.set_margin_bottom(12)
        self.listbox.set_margin_start(12)
        self.listbox.set_margin_end(12)
        apps = sorted(
            (app for app in Gio.AppInfo.get_all() if app.should_show() and app.get_id()),
            key=lambda app: app.get_display_name().casefold(),
        )
        for app in apps:
            row = Adw.ActionRow(title=app.get_display_name(), subtitle=app.get_id(), activatable=True)
            icon = app.get_icon()
            row.add_prefix(
                Gtk.Image.new_from_gicon(icon)
                if icon is not None
                else Gtk.Image(icon_name="application-x-executable-symbolic")
            )
            check = Gtk.Image(icon_name="object-select-symbolic")
            check.set_visible(app.get_id() == current)
            row.add_suffix(check)
            row._search_text = f"{app.get_display_name()} {app.get_id()}".casefold()
            row.connect("activated", self._choose, app.get_id())
            self.listbox.append(row)
        search.connect("search-changed", self._search_changed)

        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(self.listbox)
        content.append(scroll)
        toolbar.set_content(content)
        self.set_content(toolbar)

    def _search_changed(self, entry):
        query = entry.get_text().strip().casefold()
        self.listbox.set_filter_func(lambda row: not query or query in row._search_text)

    def _choose(self, _row, desktop_id):
        self._selected(desktop_id)
        self.close()


class ActionChooser(Adw.Window):
    """Non-recycling action list; avoids Gtk.DropDown touch/scroll mis-hits."""

    def __init__(self, parent, title, setting):
        super().__init__(transient_for=parent, modal=True, title=title)
        self.set_default_size(460, 610)
        self.parent_window = parent
        self.setting = setting
        current = parent.settings.get_string(setting)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())
        choices = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        choices.set_margin_top(12)
        choices.set_margin_bottom(12)
        choices.set_margin_start(12)
        choices.set_margin_end(12)
        for action in actions_for(setting):
            row = Adw.ActionRow(title=_(action.label), activatable=True)
            row.add_prefix(Gtk.Image(icon_name=action.icon_name))
            check = Gtk.Image(icon_name="object-select-symbolic")
            check.set_visible(action.action_id == current)
            row.add_suffix(check)
            row.connect("activated", self._choose, action.action_id)
            choices.append(row)

        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(choices)
        toolbar.set_content(scroll)
        self.set_content(toolbar)

    def _choose(self, _row, action_id):
        self.close()
        if action_id == "app":
            GLib.idle_add(self.parent_window._choose_application, self.setting)
        elif action_id == "command":
            GLib.idle_add(self.parent_window._edit_command, self.setting)
        elif action_id == "key":
            GLib.idle_add(self.parent_window._choose_key, self.setting)
        else:
            self.parent_window.settings.set_string(self.setting, action_id)


class CompanionWindow(Adw.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application, title="Galaxy Companion")
        self.set_default_size(960, 760)
        # Small enough for a phone held upright; the breakpoint takes it from there.
        self.set_size_request(360, 294)
        if ICONS.is_dir():
            Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(str(ICONS))
        self.device = device.current()
        self.settings = Gio.Settings.new("io.github.agcarbajo.GalaxyCompanion")
        self.hardware = HardwareClient()
        self.action_buttons = {}
        self.key_rows = {}
        self._updating_remote_switch = False
        self.hardware.connect("state-changed", self._update_hardware)
        self.settings.connect("changed::known-keyboard-model", self._known_keyboard_changed)
        self.settings.connect("changed::known-keyboard-name", self._known_keyboard_changed)
        self.settings.connect("changed::spen-remote-enabled", self._remote_settings_changed)
        self.settings.connect("changed::spen-remote-mode", self._remote_settings_changed)
        self._build()
        key_controller = Gtk.EventControllerKey()
        key_controller.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        key_controller.connect("key-pressed", self._key_pressed)
        self.add_controller(key_controller)
        self.connect("close-request", self._close_requested)
        self._update_hardware()

    def _build(self):
        about = Gtk.Button(icon_name="help-about-symbolic", tooltip_text=_("About"))
        about.connect("clicked", self._show_about)

        # One page per piece of hardware this device actually has.  The
        # builders stay unconditional inside; what changes is whether they
        # run, so a page never exists half-wired to hardware that is absent.
        has = self.device.has
        self.view_stack = Adw.ViewStack(vexpand=True)
        self.fingerprint_page = None
        self.update_page = None
        self.update_stack_page = None
        self.home_page = HomePage(self)
        self.view_stack.add_titled_with_icon(self.home_page, "home", _("Home"), "go-home-symbolic")
        # A digitizer alone has nothing to configure: the options live on the
        # silo's driver and the button actions arrive over Bluetooth.
        if has("spen") and (has("spen-dock") or has("spen-remote")):
            self.view_stack.add_titled_with_icon(self._pen_page(), "pen", "S Pen", "input-tablet-symbolic")
        if has("keyboard-cover"):
            self.view_stack.add_titled_with_icon(
                self._keyboard_page(), "keyboard", _("Cover keyboard"), "input-keyboard-symbolic"
            )
        # Sound & vibration: the speaker equalizer first, then vibration.
        if equalizer.available() or has("haptics"):
            sound = SoundPage(self) if equalizer.available() else self._page()
            if has("haptics"):
                for group in self._haptics_groups():
                    sound.add(group)
            self.view_stack.add_titled_with_icon(
                sound, "sound", _("Sound & vibration"), "audio-speakers-symbolic"
            )
        # System: the flashlight and what the hardware buttons do.
        self.view_stack.add_titled_with_icon(
            self._system_settings_page(), "system", _("System"), "preferences-system-symbolic"
        )
        if has("notification-led"):
            self.view_stack.add_titled_with_icon(
                LedPage(self), "led", "LED", "galaxy-companion-led-symbolic"
            )
        if boot_sets.available():
            self.view_stack.add_titled_with_icon(
                self._system_page(), "dualboot", _("Dualboot"), "drive-multidisk-symbolic"
            )
        if has("fingerprint"):
            self.fingerprint_page = FingerprintPage(self)
            self.view_stack.add_titled_with_icon(
                self.fingerprint_page, "fingerprint", _("Fingerprint"), "auth-fingerprint-symbolic"
            )
        if has("battery") and battery_info.available():
            self.view_stack.add_titled_with_icon(
                BatteryPage(self), "battery", _("Battery"), "battery-good-symbolic"
            )
        # Odds and ends; only when at least one of them applies here.
        if has("sensors") and sensors.available():
            self.view_stack.add_titled_with_icon(
                SensorsPage(self), "sensors", _("Sensors"), "find-location-symbolic"
            )
        # Only where GNOME Shell is installed, and only with something on it.
        gnome_groups = self._gnome_groups() if gnome.available() else []
        if gnome_groups:
            self.view_stack.add_titled_with_icon(
                self._gnome_page(gnome_groups), "gnome", "GNOME", "preferences-desktop-symbolic"
            )
        # Optional support for programs made for other systems: x86 programs
        # and Android apps.  The Android apps page is there whenever Android
        # can run, and shown while the subsystem is installed and on.
        self.android_apps_stack_page = None
        if subsystems.android_supported()[0]:
            self.android_apps_stack_page = self.view_stack.add_titled_with_icon(
                AndroidAppsPage(self), "android-apps", _("Android apps"), "phone-symbolic"
            )
            self.refresh_android_apps_page()
        if subsystems.x86_supported()[0] or subsystems.android_supported()[0]:
            self.view_stack.add_titled_with_icon(
                SubsystemsPage(self), "subsystems", _("Subsystems"), "applications-system-symbolic"
            )
        debugging = has("adb") and adb.available()
        sleep = has("sleep-mode") and sleep_mode.available()
        speakers = speaker_protection.available()
        if debugging or sleep or speakers or developer_has_extras():
            self.view_stack.add_titled_with_icon(
                DeveloperPage(self, debugging=debugging, sleep=sleep, speakers=speakers), "developer",
                _("Developer"), "applications-engineering-symbolic"
            )
        if other_page.has_options():
            self.view_stack.add_titled_with_icon(
                other_page.OtherPage(self), "other", _("Other"), "view-more-symbolic"
            )
        if update_bundle.supported():
            self.update_page = UpdatePage(self)
            self.update_stack_page = self.view_stack.add_titled_with_icon(
                self.update_page, "updates", _("Updates"), "software-update-available-symbolic"
            )
        self.refresh_update_badge()
        pages = self.view_stack.get_pages()
        if pages.get_n_items() == 1:
            self.home_page.show_empty_note()
        # Pages in a sidebar, as in GNOME Settings, with a search over every
        # setting.  A sidebar with a single entry is just a label taking up
        # room: then the page has the window to itself.
        self.navigation = None
        if pages.get_n_items() > 1:
            self.navigation = Navigation(self, self.view_stack, end_widget=about)
            self.set_content(self.navigation.split_view)
        else:
            toolbar = Adw.ToolbarView(content=self.view_stack)
            header = Adw.HeaderBar()
            header.pack_end(about)
            toolbar.add_top_bar(header)
            self.set_content(toolbar)

        # Opening straight on a page is only for photographing the UI on a
        # headless compositor, where there is no pointer to click a tab with.
        initial = os.environ.get("GALAXY_COMPANION_PAGE")
        if initial and self.view_stack.get_child_by_name(initial) is not None:
            self.view_stack.set_visible_child_name(initial)

    def refresh_android_apps_page(self):
        """Show the Android apps page while the subsystem is installed and on."""
        if self.android_apps_stack_page is None:
            return
        status = subsystems.android_status()
        self.android_apps_stack_page.set_visible(status.installed and status.enabled
                                                 and status.owner)

    def refresh_update_badge(self):
        if self.update_stack_page is not None:
            self.update_stack_page.set_needs_attention(update_monitor.available(update_monitor.load()))

    def show_page(self, name):
        """Open a page, also when a narrow window is showing the sidebar."""
        if self.navigation is not None:
            self.navigation.show_page(name)
        else:
            self.view_stack.set_visible_child_name(name)

    # Hardware buttons: (settings key, title, subtitle).  Single presses are
    # the buttons' own (sleep, volume) and are not offered.
    HARDWARE_BUTTONS = (
        ("button-power-double", N_("Power: double press"),
         N_("Waits a moment after one press to tell it from two.")),
        ("button-power-hold", N_("Power: press and hold"),
         N_("Do nothing keeps asking whether to shut down.")),
        ("button-volume-up-double", N_("Volume up: double press"),
         N_("Waits a moment after one press to tell it from two.")),
        ("button-volume-up-hold", N_("Volume up: press and hold"),
         N_("Holding no longer repeats the key while this is set.")),
        ("button-volume-down-double", N_("Volume down: double press"),
         N_("Waits a moment after one press to tell it from two.")),
        ("button-volume-down-hold", N_("Volume down: press and hold"),
         N_("Holding no longer repeats the key while this is set.")),
    )

    def _system_settings_page(self):
        if self.device.has("flashlight") and flashlight.available():
            page = FlashlightPage()
        else:
            page = self._page()
        buttons = Adw.PreferencesGroup(
            title=_("Buttons"),
            description=_("Actions for a double press or a press and hold. "
                          "Do nothing leaves the button exactly as it is."),
        )
        for setting, title, subtitle in self.HARDWARE_BUTTONS:
            buttons.add(self._action_row(setting, _(title), _(subtitle)))
        page.add(buttons)
        if touch_sensitivity.available():
            touch = Adw.PreferencesGroup(title=_("Touchscreen"))
            self.touch_sensitivity_row = Adw.SwitchRow(
                title=_("Increased touch sensitivity"),
                subtitle=_("For screen protectors and gloves, as Touch sensitivity on Android. "
                           "May register touches more easily."),
                active=touch_sensitivity.enabled(),
            )
            self.touch_sensitivity_row.add_prefix(Gtk.Image(icon_name="input-touchscreen-symbolic"))
            self._touch_sensitivity_applying = False
            self.touch_sensitivity_row.connect("notify::active", self._touch_sensitivity_changed)
            touch.add(self.touch_sensitivity_row)
            page.add(touch)
        if usb_data.available():
            usb = Adw.PreferencesGroup(title="USB")
            self.usb_data_row = Adw.SwitchRow(
                title=_("USB data"),
                subtitle=_("File access, USB debugging and USB devices over the USB-C port. "
                           "Charging always works. Applies only while Fedora runs."),
            )
            self.usb_data_row.add_prefix(Gtk.Image(icon_name="drive-removable-media-symbolic"))
            self.usb_data_row.set_active(usb_data.enabled())
            self.usb_data_row.connect("notify::active", self._usb_data_toggled)
            usb.add(self.usb_data_row)
            page.add(usb)
        self.system_settings_page = page
        return page

    def _touch_sensitivity_changed(self, row, _param):
        if self._touch_sensitivity_applying:
            return
        try:
            process = Gio.Subprocess.new(
                ["pkexec", "/usr/libexec/galaxy-companion-charge-limit", "touch-sensitivity",
                 "on" if row.get_active() else "off"],
                Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            self._touch_sensitivity_restore()
            return
        process.wait_check_async(None, self._touch_sensitivity_applied)

    def _touch_sensitivity_applied(self, process, result):
        try:
            process.wait_check_finish(result)
        except GLib.Error:
            self._touch_sensitivity_restore()

    def _touch_sensitivity_restore(self):
        self._touch_sensitivity_applying = True
        self.touch_sensitivity_row.set_active(touch_sensitivity.enabled())
        self._touch_sensitivity_applying = False

    def _usb_data_toggled(self, row, _param):
        wanted = row.get_active()
        if wanted == usb_data.enabled():
            return
        row.set_sensitive(False)
        try:
            process = Gio.Subprocess.new(
                ["pkexec", usb_data.HELPER, "on" if wanted else "off"],
                Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            row.set_active(usb_data.enabled())
            row.set_sensitive(True)
            return

        def finished(process, result):
            try:
                process.wait_finish(result)
            except GLib.Error:
                pass
            # Whatever happened (a dismissed prompt included), show the truth.
            row.set_active(usb_data.enabled())
            row.set_sensitive(True)

        process.wait_async(None, finished)

    @staticmethod
    def _page():
        page = Adw.PreferencesPage()
        page.set_margin_top(18)
        page.set_margin_bottom(18)
        return page

    # -- fingerprint settings lifecycle ------------------------------------

    def _key_pressed(self, _controller, keyval, _keycode, _state):
        if (keyval == Gdk.KEY_Escape and self.fingerprint_page is not None
                and self.fingerprint_page.running):
            self.fingerprint_page.cancel()
            return True
        return False

    def _close_requested(self, _window):
        if self.update_page is not None and self.update_page.busy:
            self.view_stack.set_visible_child_name("updates")
            return True
        if self.fingerprint_page is None:
            return False
        if self.fingerprint_page.running:
            self.fingerprint_page.closing = True
            self.fingerprint_page.cancel()
            return True
        self.fingerprint_page.dispose()
        return False

    # -- dual boot -----------------------------------------------------------

    @staticmethod
    def _format_size(value):
        """Sizes people recognise: GB as the disk is sold, not GiB."""
        gb = value / 1_000_000_000
        if gb >= 100:
            return f"{gb:.0f} GB"
        return f"{gb:.1f} GB"

    def _system_page(self):
        """Which system boots next, how much room each has, and how to swap.

        Everything privileged happens in the libexec helpers behind polkit;
        this page only asks and reports.  It has two faces: the dual-boot one,
        and a plain explanation for a device where only Linux is saved yet.
        """
        self.boot_stack = Gtk.Stack(vexpand=True)

        self.boot_empty = Adw.StatusPage(
            icon_name="drive-multidisk-symbolic",
            title=_("Dual boot is not set up"),
            description=_(
                "Only one system is saved. Start Android once and open the "
                "Dualboot app there: it saves Android's boot partitions, and "
                "then either system can restart into the other."
            ),
        )
        empty = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        empty.append(self.boot_empty)
        modes = self._reboot_modes_group()
        for group in (modes, self._factory_reset_group()):
            if group is None:
                continue
            clamp = Adw.Clamp(maximum_size=720, margin_start=12, margin_end=12, margin_bottom=24)
            clamp.set_child(group)
            empty.append(clamp)
        self.boot_stack.add_named(empty, "empty")

        page = self._page()

        # One list, not two: which system is running and which one you can
        # switch to are the same question asked from either side.
        parts = [name for name, _size, _fallback in device.current().boot_partitions]
        self.boot_systems = Adw.PreferencesGroup(
            title=_("Systems"),
            description=_(
                "The systems take turns on the boot partitions ({partitions}). "
                "The device restarts into the one you choose; your files stay "
                "where they are."
            ).format(partitions=", ".join(parts)),
        )
        self.boot_loading_row = Adw.ActionRow(
            title=_("Reading…"),
            subtitle=_("Checking the boot partitions."),
        )
        self.boot_systems.add(self.boot_loading_row)
        page.add(self.boot_systems)

        self.boot_storage = Adw.PreferencesGroup(
            title=_("Storage"),
            description=_("Each system has its own share of the internal storage."),
        )
        page.add(self.boot_storage)

        self.boot_progress = Adw.PreferencesGroup()
        self.boot_progress_label = Gtk.Label(
            wrap=True,
            xalign=0,
            margin_top=6,
            margin_bottom=6,
            margin_start=12,
            margin_end=12,
        )
        self.boot_progress.add(self.boot_progress_label)
        self.boot_progress.set_visible(False)
        page.add(self.boot_progress)

        modes = self._reboot_modes_group()
        if modes is not None:
            page.add(modes)

        # Phrased as what it does, not as what it removes: a switch called
        # "ask for the password" would read inverted against the helper it
        # drives, and this is not a setting to be confused about.
        self.boot_noask_group = Adw.PreferencesGroup(title=_("Password"))
        self.boot_noask_row = Adw.SwitchRow(
            title=_("Switch systems without the password"),
            subtitle=_(
                "There is no confirmation window: the password is the "
                "confirmation. Without it, anyone holding the unlocked device "
                "can restart it into the other system."
            ),
        )
        self.boot_noask_row.add_prefix(Gtk.Image(icon_name="dialog-password-symbolic"))
        self._updating_noask_switch = False
        self.boot_noask_row.set_sensitive(False)
        self.boot_noask_row.connect("notify::active", self._boot_noask_toggled)
        self.boot_noask_group.add(self.boot_noask_row)
        self.boot_noask_group.set_visible(boot_sets.noask_available())
        page.add(self.boot_noask_group)

        reset = self._factory_reset_group()
        if reset is not None:
            page.add(reset)

        self.boot_stack.add_named(page, "content")
        self.boot_stack.set_visible_child_name("content")

        self._boot_rows = []
        self._boot_storage_rows = []
        # The switch is filled in by the same reading that fills the list;
        # boot-status carries it, so it costs no second call and no prompt.
        self._boot_refresh()
        return self.boot_stack

    FACTORY_RESET_HELPER = "/usr/libexec/galaxy-companion-factory-reset"

    def _factory_reset_group(self):
        """Erase every user's data and start again from GNOME's first setup."""
        if not os.path.exists(self.FACTORY_RESET_HELPER):
            return None
        group = Adw.PreferencesGroup(title=_("Factory reset"))
        row = Adw.ActionRow(
            title=_("Erase all data"),
            subtitle=_("Removes every account and its files, and starts again from the "
                       "first-time setup. The system and installed software stay."),
        )
        row.add_prefix(Gtk.Image(icon_name="edit-clear-all-symbolic"))
        button = Gtk.Button(label=_("Erase…"), valign=Gtk.Align.CENTER,
                            css_classes=["destructive-action"])
        button.connect("clicked", self._factory_reset_clicked)
        row.add_suffix(button)
        group.add(row)
        return group

    def _factory_reset_clicked(self, _button):
        dialog = Adw.AlertDialog(
            heading=_("Erase all data?"),
            body=_(
                "The device restarts and erases every account with all of its files, "
                "saved Wi-Fi networks, Bluetooth pairings, fingerprints and settings. "
                "Then it starts the first-time setup, as when it was new.\n\n"
                "The system, installed software and the way back to Android are kept. "
                "This cannot be undone: copy anything you want to keep first."
            ),
        )
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("erase", _("Erase and restart"))
        dialog.set_response_appearance("erase", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")

        def response(_dialog, answer):
            if answer != "erase":
                return
            try:
                process = Gio.Subprocess.new(
                    ["pkexec", self.FACTORY_RESET_HELPER, "schedule"],
                    Gio.SubprocessFlags.STDERR_PIPE | Gio.SubprocessFlags.STDOUT_SILENCE)
            except GLib.Error as error:
                self._factory_reset_failed(error.message)
                return
            process.communicate_utf8_async(None, None, self._factory_reset_finished, None)

        dialog.connect("response", response)
        dialog.present(self)

    def _factory_reset_finished(self, process, result, _data):
        try:
            _ok, _out, err = process.communicate_utf8_finish(result)
        except GLib.Error as error:
            self._factory_reset_failed(error.message)
            return
        status = process.get_exit_status() if process.get_if_exited() else -1
        # Success restarts the device; 126/127 is a dismissed password prompt.
        if not process.get_successful() and status not in (126, 127):
            self._factory_reset_failed((err or "").strip())

    def _factory_reset_failed(self, message):
        dialog = Adw.AlertDialog(heading=_("The data could not be erased"), body=message)
        dialog.add_response("close", _("Close"))
        dialog.present(self)

    REBOOT_MODE_ROWS = {
        "recovery": (N_("Recovery"), N_("The recovery partition, such as TWRP."), "system-reboot-symbolic"),
        "download": (N_("Download mode"), N_("For flashing with Odin or Heimdall over USB."), "folder-download-symbolic"),
    }

    def _reboot_modes_group(self):
        """Restarts into recovery and Download mode, where the kernel has them."""
        modes = boot_sets.reboot_modes()
        if not modes:
            return None
        group = Adw.PreferencesGroup(title=_("Restart into"))
        for mode in modes:
            title, subtitle, icon = self.REBOOT_MODE_ROWS[mode]
            row = Adw.ActionRow(title=_(title), subtitle=_(subtitle))
            row.add_prefix(Gtk.Image(icon_name=icon))
            button = Gtk.Button(label=_("Restart"), valign=Gtk.Align.CENTER)
            button.connect("clicked", self._reboot_mode_clicked, mode)
            row.add_suffix(button)
            group.add(row)
        return group

    def _reboot_mode_clicked(self, button, mode):
        button.set_sensitive(False)
        boot_sets.reboot_into(mode, lambda ok, message: self._reboot_mode_done(button, ok, message))

    def _reboot_mode_done(self, button, ok, message):
        button.set_sensitive(True)
        if not ok and message:
            self.boot_progress.set_visible(True)
            self.boot_progress_label.set_text(message)
        return False

    def _storage_widget(self, store):
        """One bar for the whole disk, split by system.

        Adwaita has no storage widget, so this is drawn: a single rounded bar
        whose width is the internal storage, divided in proportion to each
        system's partition.  Linux shows what it uses inside its own share;
        Android's share is drawn plain, because its usage genuinely cannot be
        read from here — it encrypts its data — and a bar that guessed would be
        worse than one that admits it.
        """
        linux = store.get("linux")
        android = store.get("android")
        total = (linux["total"] if linux else 0) + (android["total"] if android else 0)
        if not total:
            return None

        # Muted so the bar reads as one object, not two competing colours.
        used_rgba = Gdk.RGBA()
        used_rgba.parse("#3584e4")
        free_rgba = Gdk.RGBA()
        free_rgba.parse("#3584e4")
        free_rgba.alpha = 0.28
        android_rgba = Gdk.RGBA()
        android_rgba.parse("#26a269")
        android_rgba.alpha = 0.55

        segments = []
        if linux:
            if linux["known"] and linux["used"]:
                segments.append((linux["used"] / total, used_rgba))
                segments.append(((linux["total"] - linux["used"]) / total, free_rgba))
            else:
                segments.append((linux["total"] / total, free_rgba))
        if android:
            segments.append((android["total"] / total, android_rgba))

        box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL,
            spacing=10,
            margin_top=14,
            margin_bottom=14,
            margin_start=12,
            margin_end=12,
        )

        # Without hexpand a DrawingArea is allocated no width at all, and the
        # bar silently draws into nothing.
        area = Gtk.DrawingArea(content_height=18, hexpand=True)
        area.set_draw_func(self._draw_storage_bar, segments)
        box.append(area)

        legend = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        if linux:
            legend.append(self._legend_item(
                used_rgba,
                "Linux",
                _("{used} of {total} used").format(
                    used=self._format_size(linux["used"]),
                    total=self._format_size(linux["total"]),
                ),
            ))
        if android:
            legend.append(self._legend_item(
                android_rgba,
                "Android",
                self._format_size(android["total"]),
            ))
        box.append(legend)

        box.append(Gtk.Label(
            label=_("Android's usage cannot be read from Linux: it encrypts its data."),
            css_classes=["dim-label", "caption"],
            xalign=0,
            wrap=True,
        ))
        return box

    @staticmethod
    def _draw_storage_bar(_area, cr, width, height, segments):
        radius = height / 2
        cr.new_path()
        cr.arc(radius, radius, radius, 1.5708, 4.7124)
        cr.arc(width - radius, radius, radius, 4.7124, 1.5708)
        cr.close_path()
        cr.clip()

        cr.set_source_rgba(0.5, 0.5, 0.5, 0.18)
        cr.rectangle(0, 0, width, height)
        cr.fill()

        x = 0.0
        for fraction, rgba in segments:
            span = width * fraction
            cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, rgba.alpha)
            cr.rectangle(x, 0, span, height)
            cr.fill()
            x += span

        # A hairline where the two systems meet, so the split is readable even
        # when the colours sit close together.
        if len(segments) > 1:
            boundary = width * sum(f for f, _ in segments[:-1])
            cr.set_source_rgba(1, 1, 1, 0.55)
            cr.rectangle(boundary - 1, 0, 2, height)
            cr.fill()

    @staticmethod
    def _legend_item(rgba, title, detail):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        dot = Gtk.DrawingArea(content_width=12, content_height=12, valign=Gtk.Align.CENTER)

        def draw_dot(_area, cr, width, height, _data=None):
            cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, max(rgba.alpha, 0.75))
            cr.arc(width / 2, height / 2, min(width, height) / 2, 0, 6.2832)
            cr.fill()

        dot.set_draw_func(draw_dot)
        row.append(dot)

        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        text.append(Gtk.Label(label=title, css_classes=["heading"], xalign=0))
        text.append(Gtk.Label(label=detail, css_classes=["dim-label", "caption"], xalign=0))
        row.append(text)
        return row

    def _boot_refresh(self):
        boot_sets.read_status(self._boot_status_ready)

    def _boot_status_ready(self, status):
        if self.boot_loading_row is not None:
            self.boot_systems.remove(self.boot_loading_row)
            self.boot_loading_row = None
        for row in self._boot_rows:
            self.boot_systems.remove(row)
        self._boot_rows = []
        for row in self._boot_storage_rows:
            self.boot_storage.remove(row)
        self._boot_storage_rows = []

        # Absent when the reading failed, and then the switch stays untouched
        # and insensitive rather than claiming a state nobody could read.
        if "noask" in status:
            self._boot_noask_settled(bool(status["noask"]))

        if status.get("error"):
            self.boot_stack.set_visible_child_name("content")
            row = Adw.ActionRow(
                title=_("Could not read the system"),
                subtitle=status["error"],
            )
            self.boot_systems.add(row)
            self._boot_rows.append(row)
            return False

        sets = status.get("sets", [])
        current = status.get("current")
        # Older helpers report no "running": then what the partitions hold is
        # taken to be what is running, as before.
        running = status.get("running", current)
        labels = {entry["id"]: entry["label"] for entry in sets}

        # One system is not a dual boot, so say that instead of showing an
        # empty switcher the owner cannot act on.
        if len(sets) < 2:
            self.boot_stack.set_visible_child_name("empty")
            return False
        self.boot_stack.set_visible_child_name("content")

        if current is None:
            row = Adw.ActionRow(
                title=_("Unknown system"),
                subtitle=_("The boot partitions hold images that are not saved, such as a new kernel. "
                           "Restart Linux once and it saves them by itself."),
            )
            row.add_prefix(Gtk.Image(icon_name="dialog-warning-symbolic"))
            self.boot_systems.add(row)
            self._boot_rows.append(row)

        # The running system first: it is the answer to "where am I", and the
        # rest of the list is then plainly "where else can I go".
        for entry in sorted(sets, key=lambda e: e["id"] != running):
            row = Adw.ActionRow(title=entry["label"])
            row.add_prefix(Gtk.Image(icon_name=self._icon_for(entry)))

            if entry["id"] == running:
                if current is not None and current != running:
                    row.set_subtitle(_("In use now. {system} starts on the next restart.").format(
                        system=labels.get(current, current)))
                    keep = Gtk.Button(label=_("Keep this system"), valign=Gtk.Align.CENTER)
                    keep.connect("clicked", self._boot_switch_clicked, entry["id"], False)
                    row.add_suffix(keep)
                else:
                    row.set_subtitle(_("In use now"))
                badge = Gtk.Image(icon_name="object-select-symbolic", valign=Gtk.Align.CENTER)
                badge.add_css_class("accent")
                row.add_suffix(badge)
            elif entry["complete"]:
                if entry["id"] == current:
                    row.set_subtitle(_("Starts on the next restart."))
                else:
                    row.set_subtitle(_("Ready to boot."))
                    later = Gtk.Button(label=_("On next restart"), valign=Gtk.Align.CENTER)
                    later.connect("clicked", self._boot_switch_clicked, entry["id"], False)
                    row.add_suffix(later)
                button = Gtk.Button(
                    label=_("Restart now"),
                    valign=Gtk.Align.CENTER,
                    css_classes=["suggested-action"],
                )
                button.connect("clicked", self._boot_switch_clicked, entry["id"], True)
                row.add_suffix(button)
            else:
                row.set_subtitle(_("Its images are missing or the wrong size."))

            self.boot_systems.add(row)
            self._boot_rows.append(row)

        widget = self._storage_widget(status.get("storage", {}))
        if widget is not None:
            self.boot_storage.add(widget)
            self._boot_storage_rows.append(widget)
        return False

    @staticmethod
    def _icon_for(entry):
        # Older helpers report no kind; their Linux set was always "ubuntu".
        kind = entry.get("kind") or ("linux" if "ubuntu" in entry["id"].lower() else "android")
        return "computer-symbolic" if kind == "linux" else "phone-symbolic"

    def _boot_switch_clicked(self, button, set_id, reboot=True):
        button.set_sensitive(False)
        self._boot_switch_reboots = reboot
        self.boot_progress.set_visible(True)
        self.boot_progress_label.set_text(_("Writing the boot partitions…"))
        boot_sets.switch(set_id, reboot, self._boot_progress, self._boot_finished)

    def _boot_progress(self, event):
        self.boot_progress_label.set_text(boot_sets.describe(event))
        return False

    def _boot_finished(self, ok):
        if ok and not getattr(self, "_boot_switch_reboots", True):
            # Written for the next restart: the list now says so.
            self._boot_refresh()
            return False
        if not ok:
            self.boot_progress_label.set_text(
                _("It did not finish. Nothing was restarted; check the message above.")
            )
            self._boot_refresh()
        return False

    def _boot_noask_settled(self, enabled):
        """Where the switch lands, both on first reading and after a change.

        It is set from the state read back off the system, never from the one
        the tap asked for, so cancelling the password dialog reverts the row
        by simply telling it the truth.
        """
        self._updating_noask_switch = True
        self.boot_noask_row.set_active(enabled)
        self._updating_noask_switch = False
        self.boot_noask_row.set_sensitive(True)
        return False

    def _boot_noask_toggled(self, row, _param):
        if self._updating_noask_switch:
            return
        # pkexec waits on a password dialog, which would freeze the window if
        # it ran here.  The row stays insensitive until the answer comes back.
        row.set_sensitive(False)
        boot_sets.set_noask(row.get_active(), self._boot_noask_settled)

    def _pen_page(self):
        page = self._page()
        hero = Adw.PreferencesGroup()
        picture = Gtk.Picture.new_for_resource("/io/github/agcarbajo/GalaxyCompanion/images/spen-tip-left.svg")
        picture.set_content_fit(Gtk.ContentFit.CONTAIN)
        picture.set_size_request(-1, 150)
        self.pen_picture = picture
        hero_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        hero_box.set_margin_top(12)
        hero_box.set_margin_bottom(10)
        hero_box.append(picture)
        self.pen_status = Gtk.Label(css_classes=["title-2"], wrap=True, justify=Gtk.Justification.CENTER)
        hero_box.append(self.pen_status)
        self.pen_remote_status = Gtk.Label(
            css_classes=["dim-label"], wrap=True, justify=Gtk.Justification.CENTER
        )
        hero_box.append(self.pen_remote_status)
        hero.add(hero_box)
        page.add(hero)
        self.pen_info = PenInfoGroup(self.hardware)
        page.add(self.pen_info)

        remote = Adw.PreferencesGroup(
            title=_("Remote features"),
            description=_("Use Bluetooth for air gestures or pointer mode."),
        )
        self.remote_switch = Adw.SwitchRow(
            title=_("Enable S Pen remote features"),
            subtitle=_("When disabled, Bluetooth disconnects and the S Pen remains available for writing."),
        )
        self.remote_switch.add_prefix(Gtk.Image(icon_name="bluetooth-active-symbolic"))
        self.remote_switch.connect(
            "notify::active", self._remote_switch_changed
        )
        self.bluetooth_warning = Adw.ActionRow(
            title=_("Bluetooth is turned off"),
            subtitle=_("Turn on Bluetooth to use S Pen remote features."),
        )
        self.bluetooth_warning.add_prefix(
            Gtk.Image(icon_name="bluetooth-disabled-symbolic")
        )
        remote.add(self.bluetooth_warning)
        remote.add(self.remote_switch)
        self.remote_mode_row = Adw.ComboRow(
            title=_("Remote mode"),
            subtitle=_("Air gestures and pointer mode cannot be used at the same time."),
            model=Gtk.StringList.new([_("Air gestures"), _("Pointer")]));
        self.remote_mode_row.add_prefix(Gtk.Image(icon_name="input-mouse-symbolic"))
        self.remote_mode_row.set_selected(
            1 if self.settings.get_string("spen-remote-mode") == "pointer" else 0
        )
        self.remote_mode_row.connect("notify::selected", self._remote_mode_selected)
        remote.add(self.remote_mode_row)

        status = Adw.PreferencesGroup(title=_("Battery"))
        self.battery_group = status
        self.battery_row = Adw.ActionRow(title=_("S Pen battery"))
        self.battery_icon = Gtk.Image(icon_name="battery-missing-symbolic")
        self.battery_row.add_prefix(self.battery_icon)
        self.battery_bar = Gtk.ProgressBar(width_request=220, valign=Gtk.Align.CENTER, show_text=True)
        self.battery_row.add_suffix(self.battery_bar)
        status.add(self.battery_row)
        page.add(status)

        behaviour = Adw.PreferencesGroup(
            title=_("S Pen behaviour"),
            description=_("Control touch rejection and when the digitizer is active."),
        )
        reject_touch = Adw.SwitchRow(
            title=_("Ignore finger touches while hovering"),
            subtitle=_("Reject finger input as soon as the S Pen approaches the screen."),
        )
        reject_touch.add_prefix(Gtk.Image(icon_name="touch-disabled-symbolic"))
        self.settings.bind(
            "ignore-finger-while-hovering", reject_touch, "active",
            Gio.SettingsBindFlags.DEFAULT,
        )
        behaviour.add(reject_touch)
        dock_disable = Adw.SwitchRow(
            title=_("Disable the digitizer while docked"),
            subtitle=_("Ignore every S Pen on the screen while the bundled pen is inserted."),
        )
        dock_disable.add_prefix(Gtk.Image(icon_name="system-shutdown-symbolic"))
        self.settings.bind(
            "disable-digitizer-when-docked", dock_disable, "active",
            Gio.SettingsBindFlags.DEFAULT,
        )
        behaviour.add(dock_disable)
        dock_popup = Adw.SwitchRow(
            title=_("Show the pen when it goes back in"),
            subtitle=_("A panel slides in from the silo edge with the pen's charge, and follows the screen when it rotates."),
        )
        dock_popup.add_prefix(Gtk.Image(icon_name="view-reveal-symbolic"))
        self.settings.bind(
            "pen-dock-popup", dock_popup, "active",
            Gio.SettingsBindFlags.DEFAULT,
        )
        behaviour.add(dock_popup)
        behaviour.set_visible(self.device.has("spen-dock"))
        remote.set_visible(self.device.has("spen-remote"))
        page.add(behaviour)
        page.add(remote)

        gestures = Adw.PreferencesGroup(
            title=_("Air actions"),
            description=_("Choose what the S Pen button and each air gesture should do."),
        )
        self.gesture_group = gestures
        for key, title, subtitle in GESTURES:
            gestures.add(self._action_row("gesture-" + key, _(title), _(subtitle)))
        page.add(gestures)

        pointer = Adw.PreferencesGroup(
            title=_("Pointer mode"),
            description=_("Move the S Pen in the air like a Wii Remote. Its button acts as the primary mouse button and supports dragging. Automatic screen rotation is unavailable while this mode is active."),
        )
        self.pointer_group = pointer
        pointer.add(self._scale_setting_row(
            "pointer-sensitivity", _("Sensitivity"),
            _("Controls how far the pointer moves."), 25, 500, 5,
            "preferences-system-symbolic",
        ))
        pointer.add(self._scale_setting_row(
            "pointer-smoothing", _("Smoothing"),
            _("Reduces hand jitter at the cost of a little response time."), 0, 90, 5,
            "weather-clear-symbolic",
        ))
        acceleration = Adw.SwitchRow(
            title=_("Pointer acceleration"),
            subtitle=_("Move farther when the S Pen is swung faster."),
        )
        acceleration.add_prefix(Gtk.Image(icon_name="speedometer-symbolic"))
        self.settings.bind(
            "pointer-acceleration", acceleration, "active",
            Gio.SettingsBindFlags.DEFAULT,
        )
        pointer.add(acceleration)
        page.add(pointer)
        page.add(PenTestGroup())
        self._update_remote_sections()
        return page

    def _scale_setting_row(self, setting, title, subtitle, lower, upper, step, icon):
        row = Adw.ActionRow(title=title, subtitle=subtitle)
        row.add_prefix(Gtk.Image(icon_name=icon))
        scale = Gtk.Scale(
            orientation=Gtk.Orientation.HORIZONTAL,
            adjustment=Gtk.Adjustment(
                value=self.settings.get_int(setting), lower=lower, upper=upper,
                step_increment=step, page_increment=step * 4,
            ),
            draw_value=True,
            digits=0,
            width_request=240,
            valign=Gtk.Align.CENTER,
        )
        scale.connect(
            "value-changed",
            lambda widget: self.settings.set_int(setting, round(widget.get_value())),
        )
        row.add_suffix(scale)
        return row

    def _remote_mode_selected(self, row, _param):
        self.settings.set_string(
            "spen-remote-mode", "pointer" if row.get_selected() == 1 else "gestures"
        )

    def _remote_switch_changed(self, row, _param):
        if self._updating_remote_switch or not self.hardware.state.bluetooth_available:
            return
        self.settings.set_boolean("spen-remote-enabled", row.get_active())

    def _remote_settings_changed(self, *_args):
        if hasattr(self, "remote_mode_row"):
            expected = 1 if self.settings.get_string("spen-remote-mode") == "pointer" else 0
            if self.remote_mode_row.get_selected() != expected:
                self.remote_mode_row.set_selected(expected)
            self._update_remote_sections()
            self._update_hardware()

    def _update_remote_sections(self):
        if not hasattr(self, "remote_switch"):
            return
        bluetooth = self.hardware.state.bluetooth_available
        requested = self.settings.get_boolean("spen-remote-enabled")
        enabled = bluetooth and requested and self.device.has("spen-remote")
        pointer = self.settings.get_string("spen-remote-mode") == "pointer"
        self._updating_remote_switch = True
        self.remote_switch.set_active(enabled)
        self._updating_remote_switch = False
        self.remote_switch.set_sensitive(bluetooth)
        self.bluetooth_warning.set_visible(not bluetooth)
        self.remote_mode_row.set_sensitive(enabled)
        self.battery_group.set_visible(enabled)
        self.gesture_group.set_visible(enabled and not pointer)
        self.pointer_group.set_visible(enabled and pointer)

    def _haptics_groups(self):
        notifications = Adw.PreferencesGroup(title=_("Vibration"))
        notification_enabled = Adw.SwitchRow(
            title=_("Vibrate for notifications"),
            subtitle=_("Feel a vibration when a new notification arrives."),
        )
        notification_enabled.add_prefix(
            Gtk.Image(icon_name="preferences-system-notifications-symbolic")
        )
        self.settings.bind(
            "notification-haptics-enabled", notification_enabled, "active",
            Gio.SettingsBindFlags.DEFAULT,
        )
        notifications.add(notification_enabled)
        return [notifications]

    # -- GNOME ------------------------------------------------------------------

    # (uuid, title, subtitle, shown when).  The S9+ device package carries its
    # own flashlight tile; whichever is installed is listed.
    GNOME_TILES = (
        ("dualboot@agcarbajo.github.io", N_("Dual boot"),
         N_("Restart into the other system from the quick settings."), "dual-boot"),
        ("flashlight@ubuntu-gts9u", N_("Flashlight"),
         N_("A quick settings toggle and brightness slider for the torch."), "flashlight"),
        ("flashlight@agcarbajo.github.io", N_("Flashlight"),
         N_("A quick settings toggle and brightness slider for the torch."), "flashlight"),
        ("spen-dock@agcarbajo.github.io", N_("S Pen dock"),
         N_("Shows the S Pen and its charge when it is put back in its silo."), "spen-dock"),
        ("touchup@mityax", N_("TouchUp"),
         N_("Touch gestures, an Android-style navigation bar and a better on-screen keyboard."), None),
    )

    def _gnome_groups(self):
        groups = []
        tiles = Adw.PreferencesGroup(
            title=_("Shell extensions"),
            description=_("Parts of Galaxy Companion that live in GNOME Shell."),
        )
        shown = set()
        for uuid, title, subtitle, feature in self.GNOME_TILES:
            if ((feature is not None and not self.device.has(feature)) or title in shown
                    or not gnome.installed(uuid)
                    or (feature == "dual-boot" and not boot_sets.available())):
                continue
            shown.add(title)
            row = Adw.SwitchRow(title=_(title), subtitle=_(subtitle), active=gnome.enabled(uuid))
            row.connect("notify::active", lambda r, _p, u=uuid: gnome.set_enabled(u, r.get_active()))
            tiles.add(row)
        if shown:
            groups.append(tiles)
        if self.device.has("panel-refresh"):
            groups.append(self._display_group())
        if self.device.has("haptics"):
            groups.append(self._keyboard_haptics_group())
        return groups

    def _display_group(self):
        group = Adw.PreferencesGroup(title=_("Display"))
        default_subtitle = _("Drops to 30 Hz a few seconds after the last touch, "
                             "and back at once, as on Android. Not while a video plays.")
        row = Adw.SwitchRow(title=_("Lower the refresh rate when idle"), subtitle=default_subtitle)
        row.add_prefix(Gtk.Image(icon_name="video-display-symbolic"))
        self.settings.bind(idle_refresh.SETTING, row, "active", Gio.SettingsBindFlags.DEFAULT)
        group.add(row)

        def sync(*_args):
            if not idle_refresh.kernel_ready():
                row.set_sensitive(False)
                row.set_subtitle(_("Needs a kernel that changes the refresh rate "
                                   "without a mode-set."))
                return
            try:
                state = Gio.bus_get_sync(Gio.BusType.SESSION).call_sync(
                    "org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig",
                    "org.gnome.Mutter.DisplayConfig", "GetCurrentState", None,
                    GLib.VariantType("(ua((ssss)a(siiddada{sv})a{sv})a(iiduba(ssss)a{sv})a{sv})"),
                    Gio.DBusCallFlags.NONE, -1, None).unpack()
                _connector, modes = idle_refresh.builtin(state[1])
                lowest = idle_refresh.plan(modes) is None
            except GLib.Error:
                lowest = False
            # Already the lowest rate in GNOME Settings: nothing to lower.
            row.set_sensitive(not lowest)
            row.set_subtitle(_("Off while the refresh rate in GNOME Settings is "
                               "30 Hz or lower.") if lowest else default_subtitle)

        sync()
        try:
            Gio.bus_get_sync(Gio.BusType.SESSION).signal_subscribe(
                "org.gnome.Mutter.DisplayConfig", "org.gnome.Mutter.DisplayConfig",
                "MonitorsChanged", "/org/gnome/Mutter/DisplayConfig", None,
                Gio.DBusSignalFlags.NONE, lambda *_a: GLib.idle_add(sync))
        except GLib.Error:
            pass
        return group

    def _gnome_page(self, groups):
        page = self._page()
        for group in groups:
            page.add(group)
        return page

    def _keyboard_haptics_group(self):
        group = Adw.PreferencesGroup(
            title=_("On-screen keyboard"),
            description=(
                _("The vibration motor has a fixed intensity; strength changes the pulse duration.")
                if self.device.haptics.get("fixed_intensity", True)
                else _("Strength changes how long each pulse lasts.")
            ),
        )
        enabled = Adw.SwitchRow(
            title=_("Vibrate on key press"),
            subtitle=_("Applies only to GNOME's on-screen keyboard."),
        )
        enabled.add_prefix(Gtk.Image(icon_name="input-keyboard-symbolic"))
        self.settings.bind(
            "keyboard-haptics-enabled", enabled, "active",
            Gio.SettingsBindFlags.DEFAULT,
        )
        group.add(enabled)
        self.haptics_strength = Adw.ComboRow(
            title=_("Strength"),
            subtitle=_("Used by the on-screen keyboard and the test button."),
            model=Gtk.StringList.new([_("Light"), _("Medium"), _("Strong")]),
        )
        strength = min(3, max(1, self.settings.get_int("keyboard-haptics-strength")))
        self.haptics_strength.set_selected(strength - 1)
        self.haptics_strength.connect("notify::selected", self._haptics_strength_selected)
        group.add(self.haptics_strength)
        self.haptics_test = Adw.ActionRow(
            title=_("Test selected strength"),
            subtitle=_("Reproduces exactly one on-screen keyboard key press."),
        )
        test = Gtk.Button(label=_("Test"), valign=Gtk.Align.CENTER, css_classes=["suggested-action"])
        test.connect("clicked", self._test_haptics)
        self.haptics_test.add_suffix(test)
        self.haptics_test.set_activatable_widget(test)
        group.add(self.haptics_test)
        return group

    def _haptics_strength_selected(self, row, _param):
        self.settings.set_int("keyboard-haptics-strength", row.get_selected() + 1)

    def _test_haptics(self, _button):
        strength = min(3, max(
            1, self.settings.get_int("keyboard-haptics-strength")
        ))
        self.hardware.vibrate(KEYBOARD_HAPTIC_DURATIONS_MS[strength - 1], 65535)

    def _keyboard_page(self):
        page = self._page()
        self.keyboard_empty = Adw.PreferencesGroup()
        empty = Adw.StatusPage(
            icon_name="input-keyboard-symbolic",
            title=_("Connect a compatible keyboard cover to continue"),
            description=_("Galaxy Companion will remember it, so you can configure it later even when it is disconnected."),
        )
        compatible = Gtk.Button(css_classes=["pill"], halign=Gtk.Align.CENTER)
        compatible.set_child(icon_label("view-list-symbolic", _("Compatible keyboards")))
        compatible.connect("clicked", self._show_compatible_keyboards)
        empty.set_child(compatible)
        self.keyboard_empty.add(empty)
        page.add(self.keyboard_empty)

        self.keyboard_status_group = Adw.PreferencesGroup(title=_("Cover keyboard"))
        header_buttons = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        compatible_small = Gtk.Button(icon_name="view-list-symbolic", tooltip_text=_("Compatible keyboards"), css_classes=["flat"])
        compatible_small.connect("clicked", self._show_compatible_keyboards)
        header_buttons.append(compatible_small)
        self.keyboard_status_group.set_header_suffix(header_buttons)
        self.keyboard_row = Adw.ActionRow()
        self.keyboard_row.add_prefix(Gtk.Image(icon_name="input-keyboard-symbolic"))
        self.forget_keyboard_button = Gtk.Button(
            icon_name="window-close-symbolic",
            tooltip_text=_("Forget this keyboard"),
            valign=Gtk.Align.CENTER,
            css_classes=["flat"],
        )
        self.forget_keyboard_button.connect("clicked", self._forget_keyboard)
        self.keyboard_row.add_suffix(self.forget_keyboard_button)
        self.keyboard_status_group.add(self.keyboard_row)
        page.add(self.keyboard_status_group)

        self.keyboard_mappings = Adw.PreferencesGroup(
            title=_("Special keys"),
            description=_("Choose what each dedicated or Fn shortcut should do."),
        )
        reset = Gtk.Button(css_classes=["flat"])
        reset.set_child(icon_label("edit-undo-symbolic", _("Restore defaults")))
        reset.connect("clicked", self._confirm_reset_keyboard)
        self.keyboard_mappings.set_header_suffix(reset)
        for key, title, subtitle in KEYS:
            row = self._action_row("key-" + key, _(title), _(subtitle))
            self.key_rows[key] = row
            self.keyboard_mappings.add(row)
        page.add(self.keyboard_mappings)
        return page

    def _action_row(self, setting, title, subtitle):
        row = Adw.ActionRow(title=title, subtitle=subtitle)
        choose = Gtk.Button(tooltip_text=_("Choose action"), valign=Gtk.Align.CENTER)
        choose.connect("clicked", self._choose_action, setting, title)
        row.add_suffix(choose)
        self.action_buttons[setting] = choose
        self.settings.connect("changed::" + setting, self._setting_changed, setting)
        self.settings.connect("changed::action-targets", self._target_changed, setting)
        self._refresh_action_button(setting)
        return row

    def _action_button_content(self, setting):
        action_id = self.settings.get_string(setting)
        action = action_for(setting, action_id)
        label = action_label(setting, action_id)
        targets = self.settings.get_value("action-targets").unpack()
        target = targets.get(setting, "")
        icon = action.icon_name
        if action_id == "app" and target:
            app = Gio.DesktopAppInfo.new(target)
            if app is not None:
                label = app.get_display_name()
                if app.get_icon() is not None:
                    box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
                    box.append(Gtk.Image.new_from_gicon(app.get_icon()))
                    box.append(Gtk.Label(label=label, ellipsize=3, max_width_chars=24))
                    return box
        if action_id == "key" and target:
            return icon_label(icon, chord_label(target))
        return icon_label(icon, label)

    def _refresh_action_button(self, setting):
        button = self.action_buttons.get(setting)
        if button is not None:
            button.set_child(self._action_button_content(setting))

    def _choose_action(self, _button, setting, title):
        ActionChooser(self, _("Action for {title}").format(title=title), setting).present()

    def _setting_changed(self, _settings, _key, setting):
        self._refresh_action_button(setting)

    def _target_changed(self, _settings, _key, setting):
        self._refresh_action_button(setting)

    def _choose_application(self, setting):
        current = self.settings.get_value("action-targets").unpack().get(setting, "")
        AppChooser(self, current, lambda app_id: self._save_target(setting, "app", app_id)).present()
        return GLib.SOURCE_REMOVE

    def _edit_command(self, setting):
        current = self.settings.get_value("action-targets").unpack().get(setting, "")
        entry = Gtk.Entry(text=current, placeholder_text=_("Command to execute"), hexpand=True)
        dialog = Adw.MessageDialog(
            transient_for=self,
            heading=_("Run a command"),
            body=_("Enter the command exactly as it should run in your user session."),
            extra_child=entry,
        )
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("save", _("Save"))
        dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("save")
        dialog.connect("response", self._command_response, setting, entry)
        dialog.present()
        return GLib.SOURCE_REMOVE

    def _choose_key(self, setting):
        current = self.settings.get_value("action-targets").unpack().get(setting, "")
        KeyChooser(
            self, current,
            lambda value: self._save_target(setting, "key", value),
        ).present()
        return GLib.SOURCE_REMOVE

    def _command_response(self, _dialog, response, setting, entry):
        if response == "save" and entry.get_text().strip():
            self._save_target(setting, "command", entry.get_text().strip())

    def _save_target(self, setting, action, target):
        targets = self.settings.get_value("action-targets").unpack()
        targets[setting] = target
        self.settings.set_value("action-targets", GLib.Variant("a{ss}", targets))
        self.settings.set_string(setting, action)

    def _show_compatible_keyboards(self, _button):
        window = Adw.Window(transient_for=self, modal=True, title=_("Compatible keyboards"))
        window.set_default_size(560, 560)
        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(Adw.HeaderBar())
        # Which of these has been tried on real hardware belongs in the README,
        # not here: someone reading this list wants to know whether their cover
        # is one of them, and a testing caveat next to every model answers a
        # question they did not ask.
        group = Adw.PreferencesGroup(
            title=_("Samsung keyboard covers"),
            description=_("These covers work with this {device}.").format(device=self.device.name),
        )
        group.set_margin_top(18)
        group.set_margin_bottom(18)
        group.set_margin_start(18)
        group.set_margin_end(18)
        for model, name, has_ai, has_touchpad in compatible_keyboards(self.device):
            details = []
            if has_ai:
                details.append(_("AI key"))
            if has_touchpad:
                details.append(_("touchpad"))
            subtitle = model
            if details:
                subtitle += " · " + ", ".join(details)
            row = Adw.ActionRow(title=name, subtitle=subtitle)
            row.add_prefix(Gtk.Image(icon_name="input-keyboard-symbolic"))
            group.add(row)
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(group)
        toolbar.set_content(scroll)
        window.set_content(toolbar)
        window.present()

    def _confirm_reset_keyboard(self, _button):
        dialog = Adw.MessageDialog(
            transient_for=self,
            heading=_("Restore all keyboard mappings?"),
            body=_("Every special key will return to its original action."),
        )
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("reset", _("Restore"))
        dialog.set_response_appearance("reset", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", self._reset_keyboard_response)
        dialog.present()

    def _reset_keyboard_response(self, _dialog, response):
        if response != "reset":
            return
        for key, _title, _subtitle in KEYS:
            self.settings.reset("key-" + key)
        self.settings.reset("keyboard-source-codes")
        targets = self.settings.get_value("action-targets").unpack()
        targets = {key: value for key, value in targets.items() if not key.startswith("key-")}
        self.settings.set_value("action-targets", GLib.Variant("a{ss}", targets))

    def _forget_keyboard(self, _button):
        dialog = Adw.MessageDialog(
            transient_for=self,
            heading=_("Forget this keyboard?"),
            body=_("It will appear again automatically the next time you connect it."),
        )
        dialog.add_response("cancel", _("Cancel"))
        dialog.add_response("forget", _("Forget"))
        dialog.set_response_appearance("forget", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.connect("response", self._forget_keyboard_response)
        dialog.present()

    def _forget_keyboard_response(self, _dialog, response):
        if response == "forget":
            self.settings.reset("known-keyboard-model")
            self.settings.reset("known-keyboard-name")

    def _known_keyboard_changed(self, *_args):
        self._update_keyboard()

    def _update_keyboard(self):
        if not hasattr(self, "keyboard_empty"):
            return
        state = self.hardware.state
        connected = state.keyboard_present and bool(state.keyboard_model)
        model = state.keyboard_model if connected else self.settings.get_string("known-keyboard-model")
        name = state.keyboard_name if connected else self.settings.get_string("known-keyboard-name")
        known = bool(model)
        self.keyboard_empty.set_visible(not known)
        self.keyboard_status_group.set_visible(known)
        self.keyboard_mappings.set_visible(known)
        if not known:
            return
        self.keyboard_row.set_title(name or _("Samsung Book Cover Keyboard"))
        connection = _("Connected") if connected else _("Disconnected")
        self.keyboard_row.set_subtitle(f"{model} · {connection}")
        self.forget_keyboard_button.set_visible(not connected)
        self.key_rows["galaxy-ai"].set_visible(any(
            entry[0] == model and entry[2] for entry in compatible_keyboards(self.device)
        ))

    def _update_hardware(self, *_args):
        self._update_remote_sections()
        self._update_pen()
        if hasattr(self, "haptics_test"):
            state = self.hardware.state
            self.haptics_test.set_subtitle(
                _("Reproduces exactly one on-screen keyboard key press.")
                if state.haptics_available
                else _("No vibration motor is available right now")
            )
            self.haptics_test.set_sensitive(state.haptics_available)
        self._update_keyboard()

    def _update_pen(self):
        if not hasattr(self, "pen_status"):
            return
        self.pen_info.refresh()
        state = self.hardware.state
        remote_enabled = (
            state.bluetooth_available
            and self.settings.get_boolean("spen-remote-enabled")
        )
        pointer = self.settings.get_string("spen-remote-mode") == "pointer"
        phase = remote_status_phase(
            bluetooth=state.bluetooth_available,
            enabled=self.settings.get_boolean("spen-remote-enabled"),
            docked=state.pen_state == "docked",
            paired=state.pen_bluetooth_paired,
            connected=state.pen_bluetooth_connected,
            ready=state.gesture_available,
            pairing_active=state.pen_pairing_active,
        )
        remote_status = {
            "bluetooth-off": _("Bluetooth is off; remote gestures are unavailable"),
            "remote-off": _("Bluetooth remote features are off"),
            "preparing": _("Bluetooth connected · Preparing remote features"),
            "reconnecting": _("Paired · Reconnecting"),
            "sleeping": _("Paired · Insert the S Pen to reconnect"),
            "pairing": _("Pairing S Pen…"),
            "pairing-needed": _("Could not pair · Remove and reinsert S Pen"),
            "unpaired": _("Not paired · Insert the S Pen to pair"),
        }.get(phase)
        if phase == "ready":
            remote_status = (
                _("Connected and ready for pointer mode") if pointer
                else _("Connected and ready for air gestures")
            )
        self.pen_remote_status.set_label(remote_status)
        if not remote_enabled:
            status = _("Inserted") if state.pen_state == "docked" else _("Not inserted")
        else:
            status = {
                "docked": _("Docked and charging") if state.pen_charging else _("Docked"),
                "nearby": _("Connected"),
                "paired": _("Insert the S Pen to reconnect it"),
                "unpaired": _("Not paired"),
                "unavailable": _("Hardware service unavailable"),
            }.get(state.pen_state, _("Unknown state"))
        self.pen_status.set_label(status)
        resource = {
            "tip-right": "/io/github/agcarbajo/GalaxyCompanion/images/spen-tip-right.svg",
            "tip-left": "/io/github/agcarbajo/GalaxyCompanion/images/spen-tip-left.svg",
        }.get(state.pen_orientation, "/io/github/agcarbajo/GalaxyCompanion/images/spen-tip-left.svg")
        self.pen_picture.set_resource(resource)
        self.pen_picture.set_can_shrink(True)
        self.pen_picture.set_halign(Gtk.Align.CENTER)

        if state.pen_battery >= 0:
            self.battery_icon.set_from_icon_name("battery-good-symbolic")
            self.battery_bar.set_fraction(state.pen_battery / 100)
            self.battery_bar.set_text(f"{state.pen_battery}%")
            self.battery_row.set_subtitle(_("Last measured level") if state.pen_state == "paired" else "")
        else:
            self.battery_icon.set_from_icon_name("battery-missing-symbolic")
            self.battery_bar.set_fraction(0)
            self.battery_bar.set_text(_("Unknown"))
            self.battery_row.set_subtitle(_("Insert the S Pen to read its battery"))

    def _show_about(self, _button):
        state = self.hardware.state
        summary = system_summary.rows()
        profile = self.device.profile_path or "none (generic device)"
        debug = (
            f"Application version: {VERSION}\n"
            f"Device: {self.device.name} ({self.device.id})\n"
            f"Device profile: {profile}\n"
            f"Features: {', '.join(sorted(self.device.features)) or 'none'}\n"
            f"Kernel: {os.uname().release}\n"
            f"S Pen: {state.pen_state}\n"
            f"Orientation: {state.pen_orientation}\n"
            f"Battery: {state.pen_battery}\n"
            f"Cover keyboard: {state.keyboard_model or 'not reported'}\n"
            f"Remapping: {'available' if state.remapping_available else 'unavailable'}\n"
            f"S Pen button actions: {'available' if state.button_actions_available else 'unavailable'}"
            f"\nHaptics: {'available' if state.haptics_available else 'unavailable'}"
        )
        about = Adw.AboutWindow(
            transient_for=self,
            application_name="Galaxy Companion",
            application_icon="io.github.agcarbajo.GalaxyCompanion",
            developer_name=_("Galaxy Companion contributors"),
            version=VERSION,
            website=PROJECT_URL,
            issue_url=PROJECT_URL + "/issues",
            license_type=Gtk.License.MIT_X11,
            comments=GLib.markup_escape_text(
                _("Hardware settings for the {device}.").format(device=self.device.name)
            ) + "\n\n" + system_summary.markup(summary),
            debug_info=system_summary.text(summary) + "\n\n" + debug,
            debug_info_filename="galaxy-companion-hardware.txt",
        )
        about.add_credit_section(
            _("Original port creator"),
            ["@agcarbajo https://github.com/agcarbajo"],
        )
        port = self.device.port
        if port.get("name"):
            about.add_credit_section(
                _("Hardware enablement"),
                [port["name"] + (" " + port["website"] if port.get("website") else "")],
            )
        if self.device.has("spen-remote"):
            about.add_credit_section(
                _("Air pointer inspiration"),
                ["PenMouse S — Jakub J (@jojczak)"],
            )
            about.add_link(
                _("PenMouse S on GitHub"),
                "https://github.com/jojczak/PenMouseS",
            )
        if self.device.has("keyboard-cover"):
            add_keyboard_diagnostics(about)
        about.present()
