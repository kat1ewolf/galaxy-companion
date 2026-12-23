# SPDX-License-Identifier: MIT
"""Sensors: compass, accelerometer, gyroscope, magnetometer and ambient light.

Shown when the profile lists `sensors` and ssccli is installed.  The sensor
streams run only while the page is on screen; the labels refresh five times
a second and the compass dial ten times, whatever rate the sensors report at.
"""
import math

from gi.repository import Adw, GLib, Gtk

from . import sensors
from .i18n import _

LABEL_MS = 200
DIAL_MS = 100


def _point(degrees):
    labels = {"N": _("N"), "NE": _("NE"), "E": _("E"), "SE": _("SE"),
              "S": _("S"), "SW": _("SW"), "W": _("W"), "NW": _("NW")}
    return labels[sensors.compass_point(degrees)]


class CompassDial(Gtk.DrawingArea):
    """A compass rose that turns so that its N points to magnetic north.

    The marker at the top is the direction the top edge of the tablet faces.
    """

    def __init__(self):
        super().__init__(content_width=240, content_height=240,
                         halign=Gtk.Align.CENTER, margin_top=12, margin_bottom=6)
        self.heading = None
        self.set_draw_func(self._draw)

    def _colour(self, cr, name, fallback, alpha=1.0):
        found, rgba = self.get_style_context().lookup_color(name)
        if found:
            cr.set_source_rgba(rgba.red, rgba.green, rgba.blue, alpha)
        else:
            cr.set_source_rgba(*fallback, alpha)

    def _draw(self, _area, cr, width, height):
        cx, cy = width / 2, height / 2
        radius = min(width, height) / 2 - 8
        fg = self.get_color()

        # face
        cr.arc(cx, cy, radius, 0, 2 * math.pi)
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.06)
        cr.fill_preserve()
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.35)
        cr.set_line_width(2)
        cr.stroke()

        # fixed marker for the top of the tablet
        self._colour(cr, "accent_color", (0.21, 0.52, 0.89))
        cr.move_to(cx, cy - radius - 6)
        cr.line_to(cx - 7, cy - radius + 8)
        cr.line_to(cx + 7, cy - radius + 8)
        cr.close_path()
        cr.fill()

        if self.heading is None:
            return

        cr.save()
        cr.translate(cx, cy)
        cr.rotate(-math.radians(self.heading))
        # ticks every 10 degrees, longer every 30
        for step in range(36):
            angle = math.radians(step * 10)
            inner = radius - (14 if step % 3 == 0 else 7)
            cr.move_to(math.sin(angle) * inner, -math.cos(angle) * inner)
            cr.line_to(math.sin(angle) * (radius - 2), -math.cos(angle) * (radius - 2))
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.55)
        cr.set_line_width(1.5)
        cr.stroke()
        # cardinal letters
        cr.select_font_face("Sans")
        cr.set_font_size(18)
        for label, angle in ((_("N"), 0), (_("E"), 90), (_("S"), 180), (_("W"), 270)):
            extents = cr.text_extents(label)
            rad = math.radians(angle)
            x = math.sin(rad) * (radius - 30)
            y = -math.cos(rad) * (radius - 30)
            if angle == 0:
                self._colour(cr, "error_color", (0.88, 0.11, 0.14))
            else:
                cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.9)
            cr.move_to(x - extents.width / 2 - extents.x_bearing,
                       y - extents.height / 2 - extents.y_bearing)
            cr.show_text(label)
        # needle: red half to north, grey half to south
        self._colour(cr, "error_color", (0.88, 0.11, 0.14))
        cr.move_to(0, -(radius - 48))
        cr.line_to(-9, 0)
        cr.line_to(9, 0)
        cr.close_path()
        cr.fill()
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.45)
        cr.move_to(0, radius - 48)
        cr.line_to(-9, 0)
        cr.line_to(9, 0)
        cr.close_path()
        cr.fill()
        cr.arc(0, 0, 5, 0, 2 * math.pi)
        cr.set_source_rgba(fg.red, fg.green, fg.blue, 0.9)
        cr.fill()
        cr.restore()


class SensorsPage(Adw.PreferencesPage):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.set_margin_top(18)
        self.set_margin_bottom(18)
        self.latest = {}
        self.smoothers = {"compass": sensors.Smoother(circular=True),
                          "accelerometer": sensors.Smoother(),
                          "gyroscope": sensors.Smoother(),
                          "magnetometer": sensors.Smoother()}
        self.timers = []
        self.light = sensors.LightLevel()
        self.streams = [
            sensors.SensorStream(name, lambda values, name=name: self._store(name, values))
            for name in ("compass", "accelerometer", "gyroscope", "magnetometer")
        ]

        self.add(self._compass_group())
        self.add(self._motion_group())
        self.add(self._light_group())

        self.connect("map", self._mapped)
        self.connect("unmap", self._unmapped)
        self._refresh_labels()

    # -- layout --------------------------------------------------------------

    def _row(self, group, title, subtitle=None):
        row = Adw.ActionRow(title=title)
        if subtitle:
            row.set_subtitle(subtitle)
        value = Gtk.Label(css_classes=["dim-label", "numeric"], xalign=1)
        row.add_suffix(value)
        group.add(row)
        return value

    def _compass_group(self):
        group = Adw.PreferencesGroup(
            title=_("Compass"),
            description=_("Hold the tablet flat, away from magnets and the keyboard cover. "
                          "If the heading drifts, move the tablet in a figure eight."))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.dial = CompassDial()
        self.heading_label = Gtk.Label(css_classes=["title-1", "numeric"])
        box.append(self.dial)
        box.append(self.heading_label)
        group.add(box)
        return group

    def _motion_group(self):
        group = Adw.PreferencesGroup(title=_("Motion"))
        self.accel_label = self._row(group, _("Accelerometer"), _("X, Y, Z in m/s²"))
        self.gravity_label = self._row(group, _("Total acceleration"))
        self.orientation_label = self._row(group, _("Screen orientation"))
        self.gyro_label = self._row(group, _("Gyroscope"), _("X, Y, Z in °/s"))
        self.rotation_label = self._row(group, _("Rotation speed"))
        self.mag_label = self._row(group, _("Magnetometer"), _("X, Y, Z in µT"))
        self.field_label = self._row(group, _("Field strength"))
        return group

    def _light_group(self):
        group = Adw.PreferencesGroup(
            title=_("Ambient light"),
            description=_("The level GNOME uses for automatic screen brightness."))
        self.light_label = self._row(group, _("Light level"))
        return group

    # -- updates -------------------------------------------------------------

    def _store(self, name, values):
        smoother = self.smoothers[name]
        smoother.add(values, GLib.get_monotonic_time() / 1e6)
        self.latest[name] = smoother.value()

    def _mapped(self, *_args):
        for stream in self.streams:
            stream.start()
        self.light.claim()
        self.timers = [GLib.timeout_add(LABEL_MS, self._refresh_labels),
                       GLib.timeout_add(DIAL_MS, self._refresh_dial)]

    def _unmapped(self, *_args):
        for timer in self.timers:
            GLib.source_remove(timer)
        self.timers = []
        for stream in self.streams:
            stream.stop()
        self.light.release()

    def _refresh_dial(self):
        compass = self.latest.get("compass")
        if compass is not None:
            self.dial.heading = sensors.normalise_heading(compass[0])
            self.dial.queue_draw()
        return True

    def _refresh_labels(self):
        waiting = _("Waiting for the sensor…")
        compass = self.latest.get("compass")
        if compass is not None:
            heading = sensors.normalise_heading(compass[0])
            self.heading_label.set_label(f"{heading:.0f}° {_point(heading)}")
        else:
            self.heading_label.set_label(waiting)

        accel = self.latest.get("accelerometer")
        if accel is not None:
            self.accel_label.set_label("  ".join(f"{v:+.2f}" for v in accel))
            self.gravity_label.set_label(f"{sensors.magnitude(accel):.2f} m/s²")
        else:
            self.accel_label.set_label(waiting)
            self.gravity_label.set_label("—")

        gyro = self.latest.get("gyroscope")
        if gyro is not None:
            gyro = sensors.degrees_per_second(gyro)
            self.gyro_label.set_label("  ".join(f"{v:+.1f}" for v in gyro))
            self.rotation_label.set_label(f"{sensors.magnitude(gyro):.1f} °/s")
        else:
            self.gyro_label.set_label(waiting)
            self.rotation_label.set_label("—")

        mag = self.latest.get("magnetometer")
        if mag is not None:
            self.mag_label.set_label("  ".join(f"{v:+.0f}" for v in mag))
            self.field_label.set_label(f"{sensors.magnitude(mag):.0f} µT")
        else:
            self.mag_label.set_label(waiting)
            self.field_label.set_label("—")

        orientation = self.light.orientation()
        names = {"normal": _("Normal"), "bottom-up": _("Upside down"),
                 "left-up": _("Left side up"), "right-up": _("Right side up"),
                 "undefined": _("Flat")}
        self.orientation_label.set_label(names.get(orientation, "—"))

        reading = self.light.reading()
        if reading is None:
            self.light_label.set_label(_("Not available"))
        else:
            level, unit = reading
            self.light_label.set_label(f"{level:.0f} {unit}")
        return True
