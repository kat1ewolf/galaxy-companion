# SPDX-License-Identifier: MIT
"""Android apps installed in the Android subsystem (Droidloom).

Runs as the desktop user, without privileges.  Droidloom connects the
user's own adb to Android's private adbd (10.177.0.2:5555, authorised with
~/.android/adbkey) and exports each app's launcher entry as a desktop
application; this module reads both, the way Android's own app settings
would: the user's apps, their version, storage and runtime permissions, and
uninstall, clear data, force stop and permission changes.  Every call blocks:
the page runs them in a thread.
"""
from dataclasses import dataclass, field
import json
from pathlib import Path
import re
import shutil
import subprocess

ADB_SERIAL = "10.177.0.2:5555"
DROIDLOOMCTL = "droidloomctl"
# Droidloom's own launcher and keyboard: part of the subsystem, not apps.
DROIDLOOM_OWN = "com.android.droidloom."
TIMEOUT = 20


class AndroidError(Exception):
    pass


@dataclass
class App:
    package: str
    label: str = ""
    icon: str = ""
    system: bool = False


@dataclass
class Permission:
    name: str
    granted: bool
    # Granted by the system or a policy: the user cannot change it.
    fixed: bool = False
    # Android's own short name: CAMERA, ACCESS_FINE_LOCATION...
    @property
    def short(self):
        return self.name.rsplit(".", 1)[-1]


@dataclass
class Details:
    package: str
    version: str = ""
    installed: str = ""
    updated: str = ""
    code_size: int = -1
    data_size: int = -1
    cache_size: int = -1
    permissions: list = field(default_factory=list)


# -- runtime ---------------------------------------------------------------------

def available():
    return bool(shutil.which(DROIDLOOMCTL)) and bool(shutil.which("adb"))


def _run(arguments, timeout=TIMEOUT, check=True):
    try:
        result = subprocess.run(arguments, capture_output=True, text=True,
                                check=False, timeout=timeout)
    except (OSError, subprocess.SubprocessError) as error:
        raise AndroidError(str(error)) from error
    if check and result.returncode != 0:
        raise AndroidError((result.stderr or result.stdout).strip() or
                           f"{arguments[0]} failed ({result.returncode})")
    return result.stdout


def running():
    """True when Android is up (the user's Droidloom session)."""
    try:
        return subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                               "droidloom.service"], check=False, timeout=10).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def start():
    """Start Android and wait until it has booted (up to a few minutes)."""
    _run([DROIDLOOMCTL, "start"], timeout=300)


def stop():
    _run([DROIDLOOMCTL, "stop"], timeout=180)


def shell(*arguments, timeout=TIMEOUT, check=True):
    _run(["adb", "connect", ADB_SERIAL], timeout=10, check=False)
    return _run(["adb", "-s", ADB_SERIAL, "shell", *arguments], timeout=timeout, check=check)


def launch(package):
    _run([DROIDLOOMCTL, "launch", package], timeout=120)


def install_apk(path):
    """Install (or update) an APK, starting Android when needed; Droidloom
    shows the progress and the result as a notification."""
    _run([DROIDLOOMCTL, "install", "--notify", str(path)], timeout=600)


# -- listing ---------------------------------------------------------------------

def parse_packages(text):
    """`pm list packages` output: one `package:NAME` per line."""
    return sorted(line.split(":", 1)[1].strip() for line in text.splitlines()
                  if line.startswith("package:") and line.split(":", 1)[1].strip())


def catalog():
    """Labels and icons from Droidloom's exported launcher entries, by package."""
    try:
        document = json.loads(_run([DROIDLOOMCTL, "--json", "applications"], timeout=30))
    except (AndroidError, ValueError):
        return {}
    entries = document.get("applications", document) if isinstance(document, dict) else document
    found = {}
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        package = entry.get("package") or entry.get("package_name") or ""
        if package and package not in found:
            found[package] = (entry.get("label") or entry.get("name") or "",
                              entry.get("icon") or entry.get("desktop_icon") or "")
    return found


def desktop_labels(directories=None):
    """Fallback: Droidloom's .desktop files name the package as StartupWMClass."""
    found = {}
    for directory in directories or (Path.home() / ".local/share/applications",):
        for path in sorted(Path(directory).glob("*.desktop")):
            try:
                text = path.read_text(errors="replace")
            except OSError:
                continue
            if "droidloom" not in text:
                continue
            fields = dict(re.findall(r"^(Name|Icon|StartupWMClass)=(.*)$", text, re.M))
            package = fields.get("StartupWMClass", "")
            if package and package not in found:
                found[package] = (fields.get("Name", ""), fields.get("Icon", ""))
    return found


def apps(include_system=False):
    """The user's apps (and, asked for, the system ones), labelled."""
    user = [package for package in parse_packages(shell("pm", "list", "packages", "-3"))
            if not package.startswith(DROIDLOOM_OWN)]
    names = desktop_labels()
    names.update(catalog())
    result = [App(package, *names.get(package, (package, ""))) for package in user]
    if include_system:
        # As Android's settings do: system apps the user can open.
        for package in parse_packages(shell("pm", "list", "packages", "-s")):
            if package in names:
                result.append(App(package, *names[package], system=True))
    result.sort(key=lambda app: (app.system, (app.label or app.package).casefold()))
    return result


# -- details ---------------------------------------------------------------------

def parse_dumpsys(package, text):
    """Version, install dates and runtime permissions from `dumpsys package`."""
    details = Details(package)
    version = re.search(r"versionName=(\S+)", text)
    details.version = version.group(1) if version else ""
    first = re.search(r"firstInstallTime=([^\n]+)", text)
    last = re.search(r"lastUpdateTime=([^\n]+)", text)
    details.installed = first.group(1).strip() if first else ""
    details.updated = last.group(1).strip() if last else ""
    seen = {}
    # "runtime permissions:" sections list "NAME: granted=true|false, flags=[...]".
    for section in re.findall(r"runtime permissions:\n((?:\s+\S+: granted=\w+.*\n?)+)", text):
        for name, granted, rest in re.findall(r"^\s+([\w.]+): granted=(\w+)(.*)$", section, re.M):
            fixed = "SYSTEM_FIXED" in rest or "POLICY_FIXED" in rest
            seen[name] = Permission(name, granted == "true", fixed)
    details.permissions = [seen[name] for name in sorted(seen)]
    return details


def parse_diskstats(package, text):
    """App, data and cache sizes from `dumpsys diskstats`, when Android has
    computed them (it does so periodically): (code, data, cache), -1 unknown."""
    def array(name):
        match = re.search(rf"^{name}: \[(.*)\]$", text, re.M)
        return [item.strip().strip('"') for item in match.group(1).split(",")] if match else []

    names = array("Package Names")
    if package not in names:
        return -1, -1, -1
    index = names.index(package)
    sizes = []
    for name in ("App Sizes", "App Data Sizes", "Cache Sizes"):
        values = array(name)
        sizes.append(int(values[index]) if index < len(values) and values[index].isdigit() else -1)
    return tuple(sizes)


def details(package):
    info = parse_dumpsys(package, shell("dumpsys", "package", package, timeout=30))
    code, data, cache = parse_diskstats(package, shell("dumpsys", "diskstats", timeout=30,
                                                       check=False))
    if code < 0:
        # The APKs themselves are readable: their size at least.
        paths = [line.split(":", 1)[1] for line in shell("pm", "path", package).splitlines()
                 if line.startswith("package:")]
        if paths:
            sizes = shell("stat", "-c", "%s", *paths, check=False).split()
            code = sum(int(size) for size in sizes if size.isdigit()) or -1
    info.code_size, info.data_size, info.cache_size = code, data, cache
    return info


# -- changes ---------------------------------------------------------------------

def uninstall(package):
    output = shell("pm", "uninstall", package, timeout=60)
    if "Success" not in output:
        raise AndroidError(output.strip() or "uninstall failed")


def clear_data(package):
    output = shell("pm", "clear", package, timeout=60)
    if "Success" not in output:
        raise AndroidError(output.strip() or "could not clear data")


def force_stop(package):
    shell("am", "force-stop", package)


def set_permission(package, permission, granted):
    shell("pm", "grant" if granted else "revoke", package, permission)


def open_settings(package):
    """Android's own app info screen, in a Droidloom window."""
    shell("am", "start", "-a", "android.settings.APPLICATION_DETAILS_SETTINGS",
          "-d", f"package:{package}")
