# SPDX-License-Identifier: MIT
"""Motion and environment sensors behind the Qualcomm Sensor Core (SSC).

The accelerometer, gyroscope, magnetometer and compass are read through libssc's
`ssccli`, one process per sensor, only while the Sensors page is on screen.
ssccli prints one line per measurement and works as a normal user.  The
ambient light level comes from iio-sensor-proxy (net.hadess.SensorProxy),
the same source GNOME's automatic brightness uses, so the page shows what
GNOME sees.

A suspend power-collapses the SSC and ends the ssccli processes; a stream
that ends while the page is shown is restarted a few seconds later.
"""
import math
import os
import re

from gi.repository import Gio, GLib

SSCCLI = "/usr/bin/ssccli"
RESTART_SECONDS = 3
# ssccli stops after --timeout seconds; a day is "until the page closes".
STREAM_TIMEOUT = 86400

_FLOAT = r"(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)"
PATTERNS = {
    "accelerometer": re.compile(
        rf"Accelerometer sensor measurement: X={_FLOAT} Y={_FLOAT} Z={_FLOAT}"),
    "magnetometer": re.compile(
        rf"Magnetometer sensor measurement: X={_FLOAT} Y={_FLOAT} Z={_FLOAT}"),
    # ssccli labels these "m/s"; the SSC reports angular velocity in rad/s.
    "gyroscope": re.compile(
        rf"Gyroscope sensor measurement: X={_FLOAT} Y={_FLOAT} Z={_FLOAT}"),
    "compass": re.compile(rf"Compass sensor measurement: {_FLOAT}"),
    "light": re.compile(rf"Light sensor measurement: {_FLOAT}"),
}

SENSOR_PROXY = ("net.hadess.SensorProxy", "/net/hadess/SensorProxy", "net.hadess.SensorProxy")

# Eight compass points, clockwise from north.  The labels are translated by
# the page.
POINTS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")


def available():
    """True when the SSC command-line client is installed."""
    return os.access(SSCCLI, os.X_OK)


def parse(sensor, line):
    """The values in one ssccli output line for `sensor`, or None."""
    pattern = PATTERNS.get(sensor)
    match = pattern.search(line) if pattern else None
    if match is None:
        return None
    values = tuple(float(v) for v in match.groups())
    if not all(math.isfinite(v) for v in values):
        return None
    return values


class Smoother:
    """The mean of the readings of the last `window` seconds.

    Sensor noise at rest is about 0.02 m/s² on the accelerometer and 2 µT on
    the magnetometer (S9+, 2026-11-15); shown raw, ten times a second, it
    reads as motion.  `circular` averages compass headings as angles, so 359°
    and 1° give 0°, not 180°.
    """

    def __init__(self, window=0.5, circular=False):
        self.window = window
        self.circular = circular
        self.samples = []

    def add(self, values, now):
        self.samples.append((now, values))
        cutoff = now - self.window
        while self.samples and self.samples[0][0] < cutoff:
            self.samples.pop(0)

    def value(self):
        if not self.samples:
            return None
        if self.circular:
            sin = sum(math.sin(math.radians(v[0])) for _t, v in self.samples)
            cos = sum(math.cos(math.radians(v[0])) for _t, v in self.samples)
            return (normalise_heading(math.degrees(math.atan2(sin, cos))),)
        count = len(self.samples)
        return tuple(sum(v[i] for _t, v in self.samples) / count
                     for i in range(len(self.samples[0][1])))


def magnitude(values):
    return math.sqrt(sum(v * v for v in values))


def degrees_per_second(values):
    """Gyroscope readings (rad/s) in degrees per second."""
    return tuple(math.degrees(v) for v in values)


def normalise_heading(degrees):
    return degrees % 360.0


def compass_point(degrees):
    """The nearest of the eight compass points for a heading in degrees."""
    return POINTS[int((normalise_heading(degrees) + 22.5) // 45) % 8]


class SensorStream:
    """One ssccli process; calls `callback(values)` for every measurement."""

    def __init__(self, sensor, callback, command=None):
        self.sensor = sensor
        self.callback = callback
        self.command = command or [SSCCLI, "--sensor", sensor, "--timeout", str(STREAM_TIMEOUT)]
        self.process = None
        self.cancellable = None
        self.running = False
        self.restart_id = 0
        self.received = 0

    def start(self):
        if self.running:
            return
        self.running = True
        self._spawn()

    def stop(self):
        self.running = False
        if self.restart_id:
            GLib.source_remove(self.restart_id)
            self.restart_id = 0
        if self.cancellable:
            self.cancellable.cancel()
            self.cancellable = None
        if self.process:
            self.process.force_exit()
            self.process = None

    def _spawn(self):
        self.restart_id = 0
        if not self.running:
            return False
        try:
            self.process = Gio.Subprocess.new(
                self.command,
                Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
        except GLib.Error:
            self.process = None
            self._schedule_restart()
            return False
        self.cancellable = Gio.Cancellable()
        stream = Gio.DataInputStream.new(self.process.get_stdout_pipe())
        stream.read_line_async(GLib.PRIORITY_DEFAULT, self.cancellable, self._line, stream)
        return False

    def _line(self, stream, result, _data):
        try:
            line, _length = stream.read_line_finish_utf8(result)
        except GLib.Error:
            return  # cancelled by stop(), or the pipe broke
        if line is None:
            self.process = None
            self._schedule_restart()
            return
        values = parse(self.sensor, line)
        if values is not None:
            self.received += 1
            self.callback(values)
        if self.running and self.cancellable:
            stream.read_line_async(GLib.PRIORITY_DEFAULT, self.cancellable, self._line, stream)

    def _schedule_restart(self):
        if self.running and not self.restart_id:
            self.restart_id = GLib.timeout_add_seconds(RESTART_SECONDS, self._spawn)


class LightLevel:
    """The ambient light level as iio-sensor-proxy reports it to GNOME."""

    def __init__(self):
        self.proxy = None
        self.claimed = False
        try:
            self.proxy = Gio.DBusProxy.new_for_bus_sync(
                Gio.BusType.SYSTEM, Gio.DBusProxyFlags.NONE, None, *SENSOR_PROXY, None)
        except GLib.Error:
            self.proxy = None

    def _property(self, name):
        if self.proxy is None:
            return None
        value = self.proxy.get_cached_property(name)
        return value.unpack() if value is not None else None

    def available(self):
        return bool(self._property("HasAmbientLight"))

    def claim(self):
        if self.available() and not self.claimed:
            try:
                self.proxy.call_sync("ClaimLight", None, Gio.DBusCallFlags.NONE, 2000, None)
                self.claimed = True
            except GLib.Error:
                pass

    def release(self):
        if self.claimed:
            try:
                self.proxy.call_sync("ReleaseLight", None, Gio.DBusCallFlags.NONE, 2000, None)
            except GLib.Error:
                pass
            self.claimed = False

    def reading(self):
        """(level, unit) or None."""
        if not self.available():
            return None
        level = self._property("LightLevel")
        unit = self._property("LightLevelUnit") or "lux"
        return (level, unit) if level is not None else None

    def orientation(self):
        """The screen orientation iio-sensor-proxy derives from the accelerometer."""
        if not self._property("HasAccelerometer"):
            return None
        return self._property("AccelerometerOrientation")
