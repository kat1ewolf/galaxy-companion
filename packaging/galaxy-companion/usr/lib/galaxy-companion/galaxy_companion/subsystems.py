# SPDX-License-Identifier: MIT
"""Subsystems: software that runs programs made for other systems.

Each subsystem is optional and downloaded on request with dnf; a clean
installation has none.  The Subsystems page lists them, and the privileged
helper (galaxy-companion-subsystems, through pkexec) installs, removes,
enables, disables and configures them.  See docs/subsystems.md.

Available now:

- **x86** (FEX-Emu): x86 and x86-64 Linux programs start like native ones.
  Fedora packages FEX with an x86-64 Fedora root filesystem and binfmt_misc
  entries; this module adds the global configuration FEX needs (which root
  filesystem, memory ordering, graphics thunks) and keeps QEMU's x86 user
  emulation (pulled in by containers-common-extra) from taking the same
  binaries.

- **Android** (Droidloom): Android apps in their own windows, sharing this
  kernel.  Droidloom's packages (runtime, Android image and base, and
  optionally Google apps) come from the port's repository; this module tells
  whether they are installed, set up for this user and allowed to run, and
  the Android apps page (android_apps.py) manages the apps themselves.

Planned: Windows programs, macOS programs (Darling).
"""
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess

HELPER = "/usr/libexec/galaxy-companion-subsystems"

# -- x86 (FEX) ----------------------------------------------------------------

X86 = "x86"
FEX_PACKAGES = ("fex-emu", "fex-emu-rootfs-fedora", "fex-emu-thunks")
# Removed with the subsystem too; installed as a dependency of fex-emu.
FEX_EXTRA_PACKAGES = ("fex-emu-filesystem",)
FEX_CONFIG = Path("/usr/share/fex-emu/Config.json")
FEX_ROOTFS = "default.erofs"
FEX_BINFMT = ("FEX-x86_64", "FEX-x86")
# QEMU registers the same x86 ELF magic; whichever registers last wins, and
# systemd registers in name order, so QEMU's would always shadow FEX's.
QEMU_X86_BINFMT = ("qemu-x86_64", "qemu-i386", "qemu-i486")
BINFMT_PROC = Path("/proc/sys/fs/binfmt_misc")
BINFMT_ETC = Path("/etc/binfmt.d")
BINFMT_USR = Path("/usr/lib/binfmt.d")
MASK_MARKER = "# Galaxy Companion subsystems"

# Memory ordering: x86 guarantees ordering that ARM does not, so FEX adds it.
ORDERING = {
    # FEX's own default: ordinary memory accesses ordered, vector and memcpy
    # accesses not.  Right for nearly everything.
    "standard": {"TSOEnabled": "1", "VectorTSOEnabled": "0", "MemcpySetTSOEnabled": "0"},
    # Everything ordered: for programs that misbehave otherwise.  Slower.
    "strict": {"TSOEnabled": "1", "VectorTSOEnabled": "1", "MemcpySetTSOEnabled": "1"},
    # Nothing ordered: fastest, and can break multithreaded programs.
    "fast": {"TSOEnabled": "0", "VectorTSOEnabled": "0", "MemcpySetTSOEnabled": "0"},
}
DEFAULT_ORDERING = "standard"
# Graphics: the root filesystem's own x86 Mesa drivers (emulated, like every
# other x86 library), or FEX's thunks into the tablet's native drivers.
GRAPHICS = ("emulated", "host")
DEFAULT_GRAPHICS = "emulated"
HOST_THUNKS = ("GL", "Vulkan")


@dataclass
class X86Settings:
    ordering: str = DEFAULT_ORDERING
    graphics: str = DEFAULT_GRAPHICS


@dataclass
class X86Status:
    supported: bool = False
    reason: str = ""
    installed: bool = False
    enabled: bool = False
    shadowed: list = field(default_factory=list)
    settings: X86Settings = field(default_factory=X86Settings)
    size: int = 0


def page_size():
    try:
        return os.sysconf("SC_PAGE_SIZE")
    except (OSError, ValueError):
        return 0


def x86_supported(machine=None, pages=None, dnf=None):
    """FEX runs on 64-bit ARM with 4 KiB pages; it is installed with dnf.

    Returns (supported, reason)."""
    machine = machine if machine is not None else platform.machine()
    if machine != "aarch64":
        return False, "not-arm64"
    if (pages if pages is not None else page_size()) != 4096:
        return False, "page-size"
    if not (dnf if dnf is not None else shutil.which("dnf")):
        return False, "no-dnf"
    return True, ""


def format_config(settings):
    """FEX's global Config.json for these settings."""
    config = {"RootFS": FEX_ROOTFS}
    config.update(ORDERING.get(settings.ordering, ORDERING[DEFAULT_ORDERING]))
    document = {"Config": config}
    if settings.graphics == "host":
        document["ThunksDB"] = {name: 1 for name in HOST_THUNKS}
    return json.dumps(document, indent=2, sort_keys=True) + "\n"


def parse_config(text):
    """The settings a Config.json written by format_config() holds."""
    try:
        document = json.loads(text)
    except (TypeError, ValueError):
        return X86Settings()
    config = document.get("Config", {}) if isinstance(document, dict) else {}
    ordering = DEFAULT_ORDERING
    for name, values in ORDERING.items():
        if all(str(config.get(key, "")) == value for key, value in values.items()):
            ordering = name
            break
    thunks = document.get("ThunksDB", {}) if isinstance(document, dict) else {}
    host = isinstance(thunks, dict) and all(int(thunks.get(n, 0) or 0) for n in HOST_THUNKS)
    return X86Settings(ordering=ordering, graphics="host" if host else "emulated")


def binfmt_registered(name, proc=None):
    """True when the binfmt_misc entry exists and is enabled."""
    try:
        first = ((proc or BINFMT_PROC) / name).read_text().splitlines()[0]
    except (OSError, IndexError):
        return False
    return first.strip() == "enabled"


def masked(name, etc=None):
    """A same-named file in /etc/binfmt.d overrides /usr/lib/binfmt.d."""
    return ((etc or BINFMT_ETC) / f"{name}.conf").exists()


def _rpm_installed(packages):
    try:
        result = subprocess.run(["rpm", "-q", *packages], capture_output=True,
                                text=True, check=False, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return False, 0
    if result.returncode != 0:
        return False, 0
    try:
        sizes = subprocess.run(["rpm", "-q", "--qf", "%{SIZE}\\n", *packages],
                               capture_output=True, text=True, check=False, timeout=20)
        size = sum(int(line) for line in sizes.stdout.split() if line.isdigit())
    except (OSError, subprocess.SubprocessError):
        size = 0
    return True, size


def x86_status():
    supported, reason = x86_supported()
    status = X86Status(supported=supported, reason=reason)
    if not supported:
        return status
    status.installed, status.size = _rpm_installed(FEX_PACKAGES)
    if not status.installed:
        return status
    status.enabled = binfmt_registered("FEX-x86_64") and not masked("FEX-x86_64")
    status.shadowed = [name for name in QEMU_X86_BINFMT if binfmt_registered(name)]
    try:
        status.settings = parse_config(FEX_CONFIG.read_text())
    except OSError:
        status.settings = X86Settings()
    return status


def human_size(size):
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1000 or unit == "GB":
            return f"{size:.1f} {unit}" if unit in ("GB", "MB") else f"{size:.0f} {unit}"
        size /= 1000
    return f"{size:.1f} GB"


# -- Android (Droidloom) ------------------------------------------------------

ANDROID = "android"
DROIDLOOM_PACKAGES = ("droidloom-runtime", "droidloom-image")
# Removed with the subsystem too; droidloom-image depends on the base.
DROIDLOOM_EXTRA_PACKAGES = ("droidloom-base",)
GAPPS_PACKAGE = "droidloom-gapps"
DROIDLOOM_SERVICE = "droidloomd.service"
DROIDLOOM_SESSION_SERVICE = "droidloom.service"
DROIDLOOM_CELL = Path("/etc/droidloom/cell.json")
DROIDLOOM_USERS = Path("/var/lib/droidloom/users")
DROIDLOOM_SETUP = "/usr/lib/droidloom/droidloom-package-helper"
SYSTEMD_ETC = Path("/etc/systemd/system")
# The port's Droidloom build lets every Android alarm wake a tablet only when
# this file says "all" (packaging/droidloom/patches/0002); otherwise only
# alarm clocks do.  Read when Android starts.
HOST_WAKE_ALARMS = Path("/etc/droidloom/host-wake-alarms")
# What install and remove download: runtime, image and base; Google apps.
ANDROID_DOWNLOAD = "about 900 MB"
GAPPS_DOWNLOAD = "about 450 MB"


@dataclass
class AndroidStatus:
    supported: bool = False
    reason: str = ""
    installed: bool = False
    enabled: bool = False
    # Google apps: the package is installed, and Android uses them (only
    # storage where Android never started without them takes them).
    gapps_installed: bool = False
    gapps: bool = False
    # Set up for this user (Droidloom's cell belongs to one desktop user).
    owner: bool = False
    # Android starts with the desktop session (Droidloom's user unit).
    autostart: bool = False
    # Every Android alarm may wake the tablet (not only alarm clocks).
    alarm_wakes: bool = False
    # Droidloom's density per unit of scale (ANDROID_DENSITIES).
    density: int = 230
    size: int = 0


def binder_available(proc=Path("/proc"), sys=Path("/sys")):
    """Android needs the kernel's Binder: binderfs, or the driver's devices."""
    try:
        if "binder" in (proc / "filesystems").read_text():
            return True
    except OSError:
        pass
    return (sys / "class/misc/binder").exists()


def android_supported(machine=None, dnf=None, binder=None):
    """Droidloom runs on 64-bit ARM and x86-64 with Binder; installed with dnf.

    Returns (supported, reason)."""
    machine = machine if machine is not None else platform.machine()
    if machine not in ("aarch64", "x86_64"):
        return False, "architecture"
    if not (dnf if dnf is not None else shutil.which("dnf")):
        return False, "no-dnf"
    if not (binder if binder is not None else binder_available()):
        return False, "no-binder"
    return True, ""


def service_masked(name, etc=None):
    """systemctl mask: a link to /dev/null in /etc/systemd/system."""
    path = (etc or SYSTEMD_ETC) / name
    try:
        return path.is_symlink() and os.readlink(path) == "/dev/null"
    except OSError:
        return False


def _cell(cell=None):
    try:
        document = json.loads((cell or DROIDLOOM_CELL).read_text())
    except (OSError, ValueError):
        return {}
    return document if isinstance(document, dict) else {}


def cell_owner(cell=None):
    """The desktop user Droidloom is set up for, or None."""
    try:
        return int(_cell(cell)["host_uid"])
    except (KeyError, TypeError, ValueError):
        return None


def cell_gapps(cell=None):
    """Droidloom's setup names the Google apps folder once Android takes them."""
    return bool(_cell(cell).get("gapps_dir"))


def alarm_wakes(path=None):
    try:
        return (path or HOST_WAKE_ALARMS).read_text().strip() == "all"
    except OSError:
        return False


def android_autostart():
    """Droidloom's user unit is enabled for the graphical session."""
    try:
        result = subprocess.run(["systemctl", "--user", "is-enabled", DROIDLOOM_SESSION_SERVICE],
                                capture_output=True, text=True, check=False, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return result.stdout.strip() == "enabled"


def set_android_autostart(on):
    """Start Android with the session, or only when an app is opened."""
    subprocess.run(["systemctl", "--user", "enable" if on else "disable",
                    DROIDLOOM_SESSION_SERVICE], capture_output=True, check=True, timeout=30)


# How big Android apps draw: Droidloom's presenter lays every window out at
# this many dots per inch per unit of the display's scale, read from the
# user's density-v1.json and applied to open windows at once (Droidloom's
# docs/architecture.md).  160 is Android's baseline: Android's dp then match
# the desktop's logical pixels.  Without the file Droidloom uses 230, sized
# for phones, which on a tablet draws everything about 1.4 times larger.
ANDROID_DENSITY_DEFAULT = 230
ANDROID_DENSITIES = (112, 128, 144, 160, 192, 230)


def android_density_file():
    config = os.environ.get("XDG_CONFIG_HOME")
    root = Path(config) if config and Path(config).is_absolute() else Path.home() / ".config"
    return root / "droidloom" / "density-v1.json"


def android_density(path=None):
    """Droidloom's dots per inch per unit of scale for every display."""
    try:
        value = json.loads((path or android_density_file()).read_text()).get("dpiPerScale")
    except (OSError, ValueError, AttributeError):
        return ANDROID_DENSITY_DEFAULT
    return int(value) if isinstance(value, (int, float)) and 72 <= value <= 1280 \
        else ANDROID_DENSITY_DEFAULT


def set_android_density(dpi, path=None):
    """Set dpiPerScale, keeping any per-display sizes (as `droidloomctl dpi`
    does, without starting Android)."""
    path = path or android_density_file()
    try:
        densities = json.loads(path.read_text())
        if not isinstance(densities, dict):
            raise ValueError(f"{path} is not a JSON object")
    except FileNotFoundError:
        densities = {}
    densities["dpiPerScale"] = int(dpi)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(densities, indent=2) + "\n")
    os.replace(temporary, path)


def android_data(uid, users=None):
    """Android's storage for this desktop user (see Droidloom's INSTALL.md)."""
    return (users or DROIDLOOM_USERS) / str(uid) / "data"


def android_status(uid=None):
    supported, reason = android_supported()
    status = AndroidStatus(supported=supported, reason=reason)
    if not supported:
        return status
    status.installed, status.size = _rpm_installed(DROIDLOOM_PACKAGES)
    if not status.installed:
        return status
    status.gapps_installed, gapps_size = _rpm_installed((GAPPS_PACKAGE,))
    _base, base_size = _rpm_installed(DROIDLOOM_EXTRA_PACKAGES)
    status.gapps = status.gapps_installed and cell_gapps()
    status.size += gapps_size + base_size
    status.enabled = not service_masked(DROIDLOOM_SERVICE)
    uid = os.getuid() if uid is None else uid
    status.owner = cell_owner() == uid
    status.alarm_wakes = alarm_wakes()
    if uid == os.getuid():
        status.autostart = android_autostart()
        status.density = android_density()
    return status
