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

Planned: Android apps, Windows programs, macOS programs (Darling).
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
