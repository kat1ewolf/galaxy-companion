# SPDX-License-Identifier: MIT
"""What the battery page shows, read from the kernel's power supply class.

The profile's `battery` section names the fuel gauge (`battery`) and the
supply that reports the adapter (`charger`).  Everything is optional: a
reading the driver does not provide is left out, never shown as zero.

Plain Python with no GObject, so it can be tested without a display.
"""
from pathlib import Path

from . import device

POWER_SUPPLY = Path("/sys/class/power_supply")

# The kernel's names for the adapter (`usb_type`), most to least specific.
USB_TYPES = {
    "SDP": "USB port",
    "DCP": "USB charger",
    "CDP": "USB charging port",
    "ACA": "USB accessory charger",
    "C": "USB-C",
    "PD": "USB Power Delivery",
    "PD_DRP": "USB Power Delivery (dual role)",
    "PD_PPS": "USB Power Delivery with PPS",
    "BrickID": "Apple charger",
}


def config():
    return device.current().battery if device.current().has("battery") else {}


def available():
    """The profile names a fuel gauge; readings it lacks are simply not shown."""
    return bool(config().get("battery"))


def _text(directory, name):
    try:
        return (Path(directory) / name).read_text().strip()
    except OSError:
        return None


def _number(directory, name):
    value = _text(directory, name)
    try:
        return int(value) if value is not None else None
    except ValueError:
        return None


def active_choice(value):
    """"Unknown SDP [PD] PD_PPS" -> "PD"; a file without brackets is the value itself."""
    if not value:
        return None
    for word in value.split():
        if word.startswith("[") and word.endswith("]"):
            return word[1:-1]
    return value if " " not in value else None


def read(root=POWER_SUPPLY, settings=None):
    """One snapshot of the battery and the adapter, in plain units.

    Volts, amps, watts, degrees Celsius and milliamp-hours; current is
    positive while the battery charges.
    """
    settings = config() if settings is None else settings
    root = Path(root)
    battery = root / settings.get("battery", "")
    charger = root / settings.get("charger", "") if settings.get("charger") else None
    info = {}

    def micro(directory, name, scale=1e6):
        value = _number(directory, name)
        return None if value is None else value / scale

    info["level"] = _number(battery, "capacity")
    info["status"] = _text(battery, "status")
    info["technology"] = _text(battery, "technology")
    info["health"] = _text(battery, "health")
    info["voltage"] = micro(battery, "voltage_now")
    info["voltage_avg"] = micro(battery, "voltage_avg")
    info["voltage_ocv"] = micro(battery, "voltage_ocv")
    info["current"] = micro(battery, "current_now")
    info["current_avg"] = micro(battery, "current_avg")
    temp = _number(battery, "temp")
    info["temperature"] = None if temp is None else temp / 10
    info["design_capacity"] = micro(battery, "charge_full_design", 1e3)
    info["full_capacity"] = micro(battery, "charge_full", 1e3)
    info["design_voltage_max"] = micro(battery, "voltage_max_design")
    info["design_voltage_min"] = micro(battery, "voltage_min_design")
    info["cycles"] = _number(battery, "cycle_count")
    info["limit_start"] = _number(battery, "charge_control_start_threshold")
    info["limit_end"] = _number(battery, "charge_control_end_threshold")
    if info["voltage"] is not None and info["current"] is not None:
        info["power"] = info["voltage"] * info["current"]
    else:
        info["power"] = None

    if charger is not None:
        online = _number(charger, "online")
        info["plugged"] = None if online is None else online > 0
        info["adapter_type"] = active_choice(_text(charger, "usb_type"))
        info["adapter_voltage"] = micro(charger, "voltage_max")
        info["adapter_current"] = micro(charger, "current_max")
    else:
        info["plugged"] = None
        info["adapter_type"] = None
        info["adapter_voltage"] = None
        info["adapter_current"] = None
    if info["plugged"] is None and info["status"]:
        info["plugged"] = info["status"] in ("Charging", "Full", "Not charging")
    return info


def adapter_name(info):
    kind = info.get("adapter_type")
    return USB_TYPES.get(kind, kind) if kind and kind != "Unknown" else None


def adapter_power(info):
    """The power the adapter agreed to give, in watts, when the driver says."""
    volts, amps = info.get("adapter_voltage"), info.get("adapter_current")
    if not volts or not amps:
        return None
    return volts * amps


def health_percent(info):
    """Full charge capacity against design, where the gauge reports both."""
    full, design = info.get("full_capacity"), info.get("design_capacity")
    if not full or not design:
        return None
    return round(100 * full / design)


def format_duration(seconds):
    """3720 -> "1 h 2 min"; under a minute or unknown -> None."""
    if not seconds or seconds < 60:
        return None
    hours, minutes = divmod(int(seconds) // 60, 60)
    if hours and minutes:
        return f"{hours} h {minutes} min"
    return f"{hours} h" if hours else f"{minutes} min"
