#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Sensors page backend: ssccli parsing, compass points, the stream runner."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging/galaxy-companion/usr/lib/galaxy-companion"))

from gi.repository import GLib  # noqa: E402

from galaxy_companion import sensors  # noqa: E402

PROFILES = ROOT / "packaging/galaxy-companion/usr/share/galaxy-companion/devices"


class ParseTests(unittest.TestCase):
    def test_ssccli_lines(self):
        self.assertEqual(
            sensors.parse("accelerometer",
                          "Accelerometer sensor measurement: X=-7.891529 Y=0.569492 Z=5.910272 m/s²"),
            (-7.891529, 0.569492, 5.910272))
        self.assertEqual(
            sensors.parse("magnetometer",
                          "Magnetometer sensor measurement: X=-64.506927 Y=-78.603790 Z=0.976320 μT"),
            (-64.506927, -78.60379, 0.97632))
        self.assertEqual(sensors.parse("compass", "Compass sensor measurement: 154.067474 °"),
                         (154.067474,))
        self.assertEqual(sensors.parse("light", "Light sensor measurement: 140.500000 Lux"),
                         (140.5,))
        # libssc 0.4.4 prints "m/s"; the values are rad/s (S9+, at rest)
        self.assertEqual(
            sensors.parse("gyroscope",
                          "Gyroscope sensor measurement: X=-0.030543 Y=-0.014661 Z=-0.012217 m/s"),
            (-0.030543, -0.014661, -0.012217))

    def test_other_lines_are_ignored(self):
        for line in ("", "Unable to initialize light sensor: UNKNOWN",
                     "** (ssccli:1): WARNING **: Mount matrix provided by firmware is all 0",
                     "Compass sensor measurement: nan °"):
            self.assertIsNone(sensors.parse("compass", line), line)
        # a line for another sensor is not this sensor's reading
        self.assertIsNone(sensors.parse(
            "magnetometer", "Accelerometer sensor measurement: X=1 Y=2 Z=3 m/s²"))
        self.assertIsNone(sensors.parse("gyroscope", "anything"))
        self.assertIsNone(sensors.parse(
            "gyroscope", "Accelerometer sensor measurement: X=1 Y=2 Z=3 m/s²"))

    def test_compass_points(self):
        cases = {0: "N", 22.4: "N", 22.5: "NE", 90: "E", 154: "SE", 180: "S",
                 225: "SW", 270: "W", 315: "NW", 337.6: "N", 359.9: "N", -10: "N", 370: "N"}
        for degrees, point in cases.items():
            self.assertEqual(sensors.compass_point(degrees), point, degrees)
        self.assertAlmostEqual(sensors.normalise_heading(-90), 270)

    def test_magnitude(self):
        self.assertAlmostEqual(sensors.magnitude((3.0, 4.0, 0.0)), 5.0)

    def test_gyroscope_in_degrees_per_second(self):
        x, y, z = sensors.degrees_per_second((3.141592653589793, -1.5707963267948966, 0.0))
        self.assertAlmostEqual(x, 180.0)
        self.assertAlmostEqual(y, -90.0)
        self.assertEqual(z, 0.0)


class SmootherTests(unittest.TestCase):
    def test_mean_over_the_window(self):
        smoother = sensors.Smoother(window=0.5)
        for t, v in ((0.0, 1.0), (0.2, 2.0), (0.4, 3.0)):
            smoother.add((v, -v), t)
        self.assertEqual(smoother.value(), (2.0, -2.0))
        smoother.add((10.0, -10.0), 1.0)   # the older readings leave the window
        self.assertEqual(smoother.value(), (10.0, -10.0))

    def test_headings_average_as_angles(self):
        smoother = sensors.Smoother(circular=True)
        smoother.add((359.0,), 0.0)
        smoother.add((1.0,), 0.1)
        self.assertAlmostEqual(smoother.value()[0] % 360, 0.0, places=6)

    def test_empty(self):
        self.assertIsNone(sensors.Smoother().value())


class StreamTests(unittest.TestCase):
    def run_stream(self, script, seconds=4, restarts=False):
        got = []
        loop = GLib.MainLoop()
        stream = sensors.SensorStream("compass", got.append, command=["sh", "-c", script])
        if not restarts:
            stream._schedule_restart = lambda: loop.quit()
        stream.start()
        GLib.timeout_add_seconds(seconds, loop.quit)
        loop.run()
        stream.stop()
        return got, stream

    def test_reads_every_measurement(self):
        got, stream = self.run_stream(
            "echo 'Compass sensor measurement: 10.0 °'; echo noise; "
            "echo 'Compass sensor measurement: 20.5 °'")
        self.assertEqual(got, [(10.0,), (20.5,)])
        self.assertEqual(stream.received, 2)
        self.assertIsNone(stream.process)

    def test_restarts_after_the_process_ends(self):
        sensors.RESTART_SECONDS = 1
        got, _stream = self.run_stream("echo 'Compass sensor measurement: 1 °'", seconds=4,
                                       restarts=True)
        self.assertGreaterEqual(len(got), 2)

    def test_stop_kills_a_running_process(self):
        stream = sensors.SensorStream("compass", lambda v: None, command=["sleep", "30"])
        stream.start()
        process = stream.process
        stream.stop()
        self.assertFalse(stream.running)
        process.wait(None)
        self.assertTrue(process.get_if_signaled())


class ProfileTests(unittest.TestCase):
    def test_s9_plus_lists_sensors(self):
        profile = json.loads((PROFILES / "gts9pwifi.json").read_text())
        self.assertIn("sensors", profile["features"])


if __name__ == "__main__":
    unittest.main()
