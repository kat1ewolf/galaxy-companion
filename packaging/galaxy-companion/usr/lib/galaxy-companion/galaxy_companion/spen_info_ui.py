# SPDX-License-Identifier: MIT
"""The S Pen page's information and test groups.

PenInfoGroup lists what the digitizer and the silo report; PenTestGroup is
a small canvas that shows the pen's live pressure, tilt and button, so the
owner can see the hardware answer without opening a drawing app.
"""
import math

from gi.repository import Adw, Gdk, GLib, Gtk, Pango

from . import device
from . import spen_info
from .i18n import _

REFRESH_SECONDS = 2


class PenInfoGroup(Adw.PreferencesGroup):
    def __init__(self, hardware):
        super().__init__(title=_("Information"))
        self.hardware = hardware
        self._timer = 0
        self.rows = {}
        for key, title in (
                ("model", _("Pen")),
                ("dock", _("Dock")),
                ("charging", _("Charging")),
                ("orientation", _("Position on the dock")),
                ("bluetooth", _("Bluetooth")),
                ("battery", _("Battery")),
                ("pressure", _("Pressure levels")),
                ("tilt", _("Tilt")),
                ("grid", _("Digitizer grid")),
                ("digitizer", _("Digitizer"))):
            row = Adw.ActionRow(title=title)
            value = Gtk.Label(css_classes=["dim-label"], valign=Gtk.Align.CENTER, xalign=1,
                              ellipsize=Pango.EllipsizeMode.END, selectable=True)
            row.add_suffix(value)
            self.rows[key] = (row, value)
            self.add(row)
        self.static = spen_info.info()
        self.connect("map", self._mapped)
        self.connect("unmap", self._unmapped)
        self.refresh()

    def _mapped(self, *_args):
        # The axes do not change; re-read them only if the digitizer was
        # missing when the page was built.
        if not self.static.get("present"):
            self.static = spen_info.info()
        self.refresh()
        if not self._timer:
            self._timer = GLib.timeout_add_seconds(REFRESH_SECONDS, self._tick)

    def _unmapped(self, *_args):
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0

    def _tick(self):
        self.refresh()
        return GLib.SOURCE_CONTINUE

    def _set(self, key, value):
        row, label = self.rows[key]
        row.set_visible(bool(value))
        if value:
            label.set_label(value)

    def refresh(self):
        settings = device.current().spen
        silo = spen_info.silo()
        state = self.hardware.state
        self._set("model", settings.get("model") or _("S Pen"))
        docked = silo.get("docked")
        self._set("dock", {"1": _("Attached"), "0": _("Detached")}.get(docked))
        charging = silo.get("charging") if docked == "1" else None
        self._set("charging", {"charging": _("Charging"), "full": _("Fully charged"),
                               "not-charging": _("Not charging")}.get(charging))
        orientation = silo.get("orientation") if docked == "1" else None
        self._set("orientation", {"upside": _("Tip to the left"),
                                  "downside": _("Tip to the right")}.get(orientation))
        if device.current().has("spen-remote"):
            if not state.bluetooth_available:
                bluetooth = _("Bluetooth is off")
            elif state.pen_bluetooth_connected:
                bluetooth = _("Connected")
            elif state.pen_bluetooth_paired:
                bluetooth = _("Paired, not connected")
            else:
                bluetooth = _("Not paired")
            self._set("bluetooth", bluetooth)
            self._set("battery", f"{state.pen_battery} %" if state.pen_battery >= 0 else None)
        else:
            self._set("bluetooth", None)
            self._set("battery", None)
        info = self.static
        self._set("pressure", info.get("pressure_levels") and f"{info['pressure_levels']:,}")
        self._set("tilt", info.get("tilt") and _("Yes, ±{range} steps").format(range=info["tilt"]))
        grid = info.get("grid")
        self._set("grid", grid and f"{grid[0]:,} × {grid[1]:,}")
        digitizer = settings.get("digitizer_input", "Wacom EMR Digitizer")
        if info.get("module_version"):
            digitizer = _("{name}, module {version}").format(name=digitizer, version=info["module_version"])
        self._set("digitizer", digitizer if info.get("present") else _("Not found"))


class PenTestGroup(Adw.PreferencesGroup):
    """Draw with the pen; the readings follow it."""

    def __init__(self):
        super().__init__(title=_("Try the S Pen"), description=_(
            "Write or draw in the box. The line follows the pressure; the readings show "
            "what the pen reports."))
        clear = Gtk.Button(label=_("Clear"), valign=Gtk.Align.CENTER, css_classes=["flat"])
        clear.connect("clicked", self._clear)
        self.set_header_suffix(clear)
        self.strokes = []
        self.area = Gtk.DrawingArea(content_height=220, hexpand=True)
        self.area.set_draw_func(self._draw)
        frame = Gtk.Frame(child=self.area, css_classes=["view"])
        self.add(frame)
        self.readout = Gtk.Label(css_classes=["dim-label", "numeric"], wrap=True, xalign=0)
        self.readout.set_margin_top(8)
        self.readout.set_label(_("Bring the S Pen to the box"))
        self.add(self.readout)

        gesture = Gtk.GestureStylus()
        gesture.connect("proximity", self._moved, False)
        gesture.connect("down", self._down)
        gesture.connect("motion", self._moved, True)
        gesture.connect("up", self._up)
        self.area.add_controller(gesture)
        self.drawing = False

    @staticmethod
    def _axis(gesture, use):
        ok, value = gesture.get_axis(use)
        return value if ok else None

    def _down(self, gesture, x, y):
        self.drawing = True
        self.strokes.append([])
        self._moved(gesture, x, y, True)

    def _up(self, gesture, x, y):
        self._moved(gesture, x, y, False)
        self.drawing = False

    def _moved(self, gesture, x, y, touching):
        pressure = self._axis(gesture, Gdk.AxisUse.PRESSURE)
        tilt_x = self._axis(gesture, Gdk.AxisUse.XTILT)
        tilt_y = self._axis(gesture, Gdk.AxisUse.YTILT)
        state = gesture.get_current_event_state()
        button = bool(state & (Gdk.ModifierType.BUTTON2_MASK | Gdk.ModifierType.BUTTON3_MASK))
        tool = gesture.get_device_tool()
        eraser = tool is not None and tool.get_tool_type() == Gdk.DeviceToolType.ERASER
        if self.drawing and touching and self.strokes:
            self.strokes[-1].append((x, y, pressure or 0.0))
            self.area.queue_draw()
        parts = [_("Touching") if self.drawing else _("Hovering")]
        if pressure is not None:
            parts.append(_("pressure {percent} %").format(percent=round(pressure * 100)))
        if tilt_x is not None and tilt_y is not None:
            # GTK normalises tilt to -1..1 (degrees / 90 on Wayland).
            parts.append(_("tilt {x}°, {y}°").format(x=round(tilt_x * 90), y=round(tilt_y * 90)))
        parts.append(_("button pressed") if button else _("button up"))
        if eraser:
            parts.append(_("eraser"))
        self.readout.set_label(" · ".join(parts))

    def _clear(self, _button):
        self.strokes = []
        self.area.queue_draw()

    def _draw(self, area, cr, _width, _height):
        color = area.get_color()
        cr.set_source_rgba(color.red, color.green, color.blue, 0.9)
        cr.set_line_cap(1)  # round
        for stroke in self.strokes:
            for (x0, y0, p0), (x1, y1, p1) in zip(stroke, stroke[1:]):
                cr.set_line_width(1 + 7 * (p0 + p1) / 2)
                cr.move_to(x0, y0)
                cr.line_to(x1, y1)
                cr.stroke()
            if len(stroke) == 1:
                x, y, p = stroke[0]
                cr.arc(x, y, (1 + 7 * p) / 2, 0, 2 * math.pi)
                cr.fill()
