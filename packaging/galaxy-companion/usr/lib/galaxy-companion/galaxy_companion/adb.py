# SPDX-License-Identifier: MIT
"""Android Debug Bridge: Developer settings and the approval agent's protocol.

The port's `gts9u-adbd` is Ubuntu's adbd with its authorization restored.  It
runs as the desktop user in `gts9u-adbd@<user>.service`, off until the owner
turns USB or wireless debugging on here, and stops again when both are off.

Approval works as on Android.  A computer adbd does not know sends its public
key, and adbd asks "the framework" over a seqpacket socket: `PK<key>`.  The
answer is exactly `OK` or `NO`.  Here the framework is the session's agent
(galaxy-companion-adb-agent), which shows the prompt and, for "Always allow
from this computer", adds the key to the user's adb_keys file.  adbd also
reports `CK<key>` when an approved computer connects and `DC<key>` when it
disconnects.

Turning debugging on or off, and restarting the daemon after authorisations
are revoked, goes through pkexec and galaxy-companion-adb.
"""
import base64
import binascii
import hashlib
import os
from pathlib import Path
import pwd
import socket
import subprocess

DAEMON = Path("/usr/libexec/gts9u-adbd/adbd")
UNIT_FILE = Path("/usr/lib/systemd/system/gts9u-adbd@.service")
HELPER = "/usr/libexec/galaxy-companion-adb"
STATE_DIR = Path("/var/lib/gts9u-adbd")
SETTINGS_DIR = STATE_DIR / "settings"
RUN_DIR = Path("/run/gts9u-adbd")
UDC_DIR = Path("/sys/class/udc")
PORT = 5555

# Requests from adbd, and the only two answers it accepts: anything after
# "OK" or "NO" makes adbd abort.
REQUEST = b"PK"
CONNECTED = b"CK"
DISCONNECTED = b"DC"
ALLOW = b"OK"
DENY = b"NO"


def available():
    """True when the port ships the daemon and its service."""
    return DAEMON.is_file() and UNIT_FILE.is_file()


def usb_supported(udc_dir=None):
    """True when the tablet has a USB device controller to offer adb on."""
    try:
        return any((udc_dir or UDC_DIR).iterdir())
    except OSError:
        return False


def current_user():
    return pwd.getpwuid(os.getuid()).pw_name


def unit(user):
    return f"gts9u-adbd@{user}.service"


def settings_path(user, base=None):
    return (base or SETTINGS_DIR) / f"{user}.env"


def keys_path(user, base=None):
    return (base or STATE_DIR) / user / "adb_keys"


def socket_path(user, base=None):
    return (base or RUN_DIR) / user / "auth.sock"


def format_settings(usb, tcp):
    return f"GTS9U_ADB_USB={1 if usb else 0}\nGTS9U_ADB_TCP={1 if tcp else 0}\n"


def parse_settings(text):
    """{"usb": bool, "tcp": bool} from a settings file; unknown lines ignored."""
    values = {}
    for line in text.splitlines():
        key, sep, value = line.strip().partition("=")
        if sep:
            values[key] = value.strip() == "1"
    return {"usb": values.get("GTS9U_ADB_USB", False), "tcp": values.get("GTS9U_ADB_TCP", False)}


def read_settings(user, base=None):
    try:
        return parse_settings(settings_path(user, base).read_text())
    except OSError:
        return {"usb": False, "tcp": False}


def active(user):
    result = subprocess.run(["systemctl", "is-active", "--quiet", unit(user)], check=False)
    return result.returncode == 0


def fingerprint(public_key):
    """Android's display form: MD5 of the decoded key, as colon-separated hex.

    `public_key` is what adbd sends after PK: "<base64> <user@host>".
    """
    if isinstance(public_key, bytes):
        public_key = public_key.decode("ascii", "replace")
    blob = public_key.strip().split(None, 1)[0] if public_key.strip() else ""
    try:
        raw = base64.b64decode(blob, validate=True)
    except (binascii.Error, ValueError):
        return None
    if not raw:
        return None
    digest = hashlib.md5(raw, usedforsecurity=False).hexdigest().upper()
    return ":".join(digest[i:i + 2] for i in range(0, len(digest), 2))


def key_comment(public_key):
    """The "user@host" the computer put after its key, if any."""
    if isinstance(public_key, bytes):
        public_key = public_key.decode("utf-8", "replace")
    parts = public_key.strip().split(None, 1)
    return parts[1].strip() if len(parts) == 2 else ""


def split_packet(data):
    """(code, payload) of one packet from adbd."""
    return bytes(data[:2]), bytes(data[2:])


def remember_key(public_key, path):
    """Add a key approved with "Always allow" to adb_keys, once."""
    if isinstance(public_key, bytes):
        public_key = public_key.decode("ascii", "replace")
    line = public_key.strip()
    if not line or "\n" in line:
        raise ValueError("not a single adb public key")
    try:
        known = path.read_text().splitlines()
    except FileNotFoundError:
        known = []
    if line in (k.strip() for k in known):
        return False
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a") as keys:
        keys.write(line + "\n")
    return True


def approved_count(path):
    try:
        return sum(1 for line in path.read_text().splitlines() if line.strip())
    except OSError:
        return 0


def forget_keys(path):
    """Revoke every "Always allow": empty the user's adb_keys."""
    try:
        with open(path, "w"):
            pass
    except FileNotFoundError:
        pass


class Framework:
    """The agent's end of adbd's framework socket."""

    def __init__(self, path):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET | socket.SOCK_CLOEXEC)
        try:
            self.sock.connect(str(path))
        except OSError:
            self.sock.close()
            raise

    def fileno(self):
        return self.sock.fileno()

    def receive(self):
        """One packet, or None when adbd closed the socket."""
        data = self.sock.recv(65536)
        return split_packet(data) if data else None

    def answer(self, allow):
        self.sock.send(ALLOW if allow else DENY)

    def close(self):
        self.sock.close()


def wireless_addresses():
    """IPv4 addresses a computer on the network could connect to."""
    try:
        out = subprocess.run(["ip", "-4", "-o", "addr", "show", "scope", "global"],
                             capture_output=True, text=True, check=False, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    addresses = []
    for line in out.splitlines():
        fields = line.split()
        if "inet" in fields:
            address = fields[fields.index("inet") + 1].split("/", 1)[0]
            addresses.append(address)
    return addresses


def set_transports(usb, tcp):
    """Turn USB and wireless debugging on or off: (ok, message)."""
    return _helper(["set", "1" if usb else "0", "1" if tcp else "0"])


def restart():
    """Restart a running daemon so that revoked computers are disconnected."""
    return _helper(["restart"])


def _helper(arguments):
    try:
        result = subprocess.run(["pkexec", HELPER, *arguments], capture_output=True,
                                text=True, check=False, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, str(error)
    message = (result.stderr or result.stdout).strip()
    return result.returncode == 0, message
