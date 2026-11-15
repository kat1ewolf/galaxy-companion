# SPDX-License-Identifier: MIT
"""What the S Pen digitizer can do, and what its silo reports right now.

The ranges come from the digitizer's evdev axes (EVIOCGABS), which the
desktop user may read as a member of `input`, like the session backend that
already reads the pen's button.  The silo state comes from the driver's
sysfs attributes named in the profile.  Anything unreadable is None.

Plain Python with no GObject, so it can be tested without a display.
"""
import fcntl
from glob import glob
import os
from pathlib import Path
import struct

from . import device

ABS_X, ABS_Y, ABS_PRESSURE, ABS_TILT_X, ABS_TILT_Y = 0x00, 0x01, 0x18, 0x1a, 0x1b
_ABSINFO = struct.Struct("6i")  # value, minimum, maximum, fuzz, flat, resolution


def _eviocgabs(axis):
    # _IOR('E', 0x40 + axis, struct input_absinfo)
    return (2 << 30) | (_ABSINFO.size << 16) | (ord("E") << 8) | (0x40 + axis)


def _read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def digitizer_event(name=None, root="/sys/class/input"):
    """/dev/input/eventN of the digitizer, or None."""
    name = name or device.current().spen.get("digitizer_input", "Wacom EMR Digitizer")
    for event in sorted(glob(os.path.join(root, "event*"))):
        if _read(os.path.join(event, "device/name")) == name:
            return "/dev/input/" + os.path.basename(event), os.path.join(event, "device")
    return None, None


def axes(path):
    """{axis: (minimum, maximum, resolution)} for the pen axes that exist."""
    found = {}
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    except OSError:
        return found
    try:
        for axis in (ABS_X, ABS_Y, ABS_PRESSURE, ABS_TILT_X, ABS_TILT_Y):
            buffer = bytearray(_ABSINFO.size)
            try:
                fcntl.ioctl(fd, _eviocgabs(axis), buffer)
            except OSError:
                continue
            _value, minimum, maximum, _fuzz, _flat, resolution = _ABSINFO.unpack(buffer)
            if maximum > minimum:
                found[axis] = (minimum, maximum, resolution)
    finally:
        os.close(fd)
    return found


def describe(axis_info):
    """Pressure levels, tilt range and the sensing grid from the axes.

    No physical size: the resolution a driver reports is not necessarily
    measured (the gts9u driver's is a constant shared by two panels).
    """
    result = {"pressure_levels": None, "tilt": None, "grid": None}
    if ABS_PRESSURE in axis_info:
        low, high, _res = axis_info[ABS_PRESSURE]
        result["pressure_levels"] = high - low + 1
    if ABS_TILT_X in axis_info and ABS_TILT_Y in axis_info:
        result["tilt"] = max(abs(v) for v in axis_info[ABS_TILT_X][:2])
    if ABS_X in axis_info and ABS_Y in axis_info:
        (x0, x1, _xres), (y0, y1, _yres) = axis_info[ABS_X], axis_info[ABS_Y]
        result["grid"] = (x1 - x0 + 1, y1 - y0 + 1)
    return result


def silo(settings=None):
    """The silo's own attributes: docked, orientation, charging (strings or None)."""
    settings = device.current().spen if settings is None else settings
    dock = settings.get("dock_attribute", "pen_docked")
    for path in glob("/sys/bus/i2c/devices/*/" + dock):
        directory = os.path.dirname(path)
        return {
            "docked": _read(path),
            "orientation": _read(os.path.join(directory, "pen_orientation")),
            "charging": _read(os.path.join(directory, "pen_charging")),
            "driver": os.path.basename(os.path.realpath(os.path.join(directory, "driver")))
            if os.path.exists(os.path.join(directory, "driver")) else None,
        }
    return {}


def info():
    """Everything the S Pen page's information group shows."""
    path, sysfs = digitizer_event()
    result = {"present": path is not None, "module_version": None}
    result.update(describe(axes(path)) if path else describe({}))
    if sysfs:
        version = _read(os.path.join(sysfs, "id/version"))
        try:
            result["module_version"] = int(version, 16) if version else None
        except ValueError:
            pass
    result.update(silo())
    return result
