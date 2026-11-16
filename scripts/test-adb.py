#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Developer settings backend: adbd's framework protocol, keys, settings, helper."""
import base64
import hashlib
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import socket
import stat
import sys
import tempfile
import threading
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packaging/galaxy-companion"
sys.path.insert(0, str(PACKAGE / "usr/lib/galaxy-companion"))

from galaxy_companion import adb  # noqa: E402

# An adb public key line as a computer sends it: base64 blob, then user@host.
BLOB = bytes(range(256)) * 2
KEY = base64.b64encode(BLOB).decode() + " someone@laptop"


def load_helper():
    path = PACKAGE / "usr/libexec/galaxy-companion-adb"
    loader = importlib.machinery.SourceFileLoader("galaxy_companion_adb_helper", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


class KeyTests(unittest.TestCase):
    def test_fingerprint_is_androids_md5_form(self):
        digest = hashlib.md5(BLOB).hexdigest().upper()
        expected = ":".join(digest[i:i + 2] for i in range(0, 32, 2))
        self.assertEqual(adb.fingerprint(KEY), expected)
        self.assertEqual(adb.fingerprint(KEY.encode()), expected)
        self.assertEqual(len(expected.split(":")), 16)

    def test_not_a_key(self):
        for bad in ("", "   ", "not*base64 x@y", b"\xff\xfe"):
            self.assertIsNone(adb.fingerprint(bad), bad)

    def test_comment(self):
        self.assertEqual(adb.key_comment(KEY), "someone@laptop")
        self.assertEqual(adb.key_comment(base64.b64encode(BLOB).decode()), "")

    def test_remember_once_private_and_forget(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "adb_keys"
            self.assertTrue(adb.remember_key(KEY, path))
            self.assertFalse(adb.remember_key(KEY + "\n", path))
            self.assertEqual(path.read_text(), KEY + "\n")
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            self.assertEqual(adb.approved_count(path), 1)
            adb.forget_keys(path)
            self.assertEqual(adb.approved_count(path), 0)
            adb.forget_keys(Path(tmp) / "missing")  # nothing to revoke is fine

    def test_one_line_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                adb.remember_key("a b\nc d", Path(tmp) / "adb_keys")


class SettingsTests(unittest.TestCase):
    def test_round_trip(self):
        for usb in (False, True):
            for tcp in (False, True):
                text = adb.format_settings(usb, tcp)
                self.assertEqual(adb.parse_settings(text), {"usb": usb, "tcp": tcp})

    def test_missing_file_is_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(adb.read_settings("nobody", Path(tmp)), {"usb": False, "tcp": False})

    def test_paths(self):
        self.assertEqual(adb.unit("alice"), "gts9u-adbd@alice.service")
        self.assertEqual(adb.socket_path("alice"), Path("/run/gts9u-adbd/alice/auth.sock"))
        self.assertEqual(adb.keys_path("alice"), Path("/var/lib/gts9u-adbd/alice/adb_keys"))

    def test_usb_controller(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(adb.usb_supported(Path(tmp)))
            (Path(tmp) / "a600000.usb").mkdir()
            self.assertTrue(adb.usb_supported(Path(tmp)))
            self.assertFalse(adb.usb_supported(Path(tmp) / "missing"))


class FrameworkProtocolTests(unittest.TestCase):
    """The agent's end against a stand-in adbd on a real seqpacket socket."""

    def exchange(self, allow):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "auth.sock"
            server = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
            server.bind(str(path))
            server.listen(1)
            got = {}

            def adbd():
                conn, _ = server.accept()
                conn.send(b"CK" + KEY.encode())   # an approved computer: no answer due
                conn.send(b"PK" + KEY.encode())
                got["answer"] = conn.recv(4096)
                conn.close()

            thread = threading.Thread(target=adbd)
            thread.start()
            framework = adb.Framework(path)
            self.assertEqual(framework.receive(), (adb.CONNECTED, KEY.encode()))
            code, payload = framework.receive()
            self.assertEqual(code, adb.REQUEST)
            self.assertEqual(payload.decode(), KEY)
            framework.answer(allow)
            thread.join(5)
            self.assertIsNone(framework.receive())  # adbd closed: reconnect later
            framework.close()
            server.close()
            return got["answer"]

    def test_allow_is_exactly_ok(self):
        # adbd CHECKs that nothing follows the code; one extra byte aborts it.
        self.assertEqual(self.exchange(True), b"OK")

    def test_deny_is_exactly_no(self):
        self.assertEqual(self.exchange(False), b"NO")

    def test_no_socket_yet(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(OSError):
            adb.Framework(Path(tmp) / "auth.sock")


class HelperTests(unittest.TestCase):
    def setUp(self):
        self.helper = load_helper()
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.patches = [
            mock.patch.object(adb, "SETTINGS_DIR", base / "settings"),
            mock.patch.object(adb, "available", return_value=True),
            mock.patch.object(adb, "usb_supported", return_value=True),
        ]
        for patch in self.patches:
            patch.start()
        self.calls = []

        def systemctl(*arguments):
            self.calls.append(arguments)
            result = mock.Mock(returncode=0, stdout="", stderr="")
            if arguments[0] == "list-units":
                result.stdout = ("gts9u-adbd@other.service loaded active running x\n"
                                 f"gts9u-adbd@{self.user}.service loaded active running x\n")
            return result

        self.user = __import__("pwd").getpwuid(os.getuid()).pw_name
        self.helper.systemctl = systemctl

    def tearDown(self):
        for patch in self.patches:
            patch.stop()
        self.tmp.cleanup()

    def run_helper(self, argv, uid=None):
        env = {"PKEXEC_UID": str(os.getuid() if uid is None else uid)}
        with mock.patch.dict(os.environ, env):
            return self.helper.main(argv)

    def test_turning_on_writes_settings_and_starts_the_users_daemon(self):
        if os.getuid() == 0:
            self.skipTest("the helper refuses root as the desktop user")
        self.assertEqual(self.run_helper(["set", "1", "0"]), 0)
        settings = adb.settings_path(self.user)
        self.assertEqual(adb.read_settings(self.user), {"usb": True, "tcp": False})
        self.assertEqual(stat.S_IMODE(settings.stat().st_mode), 0o644)
        self.assertIn(("disable", "--now", "gts9u-adbd@other.service"), self.calls)
        self.assertIn(("enable", adb.unit(self.user)), self.calls)
        self.assertIn(("restart", adb.unit(self.user)), self.calls)

    def test_both_off_stops_it(self):
        if os.getuid() == 0:
            self.skipTest("the helper refuses root as the desktop user")
        self.assertEqual(self.run_helper(["set", "0", "0"]), 0)
        self.assertIn(("disable", "--now", adb.unit(self.user)), self.calls)
        self.assertNotIn(("restart", adb.unit(self.user)), self.calls)

    def test_refusals(self):
        with self.assertRaises(SystemExit):
            self.run_helper(["set", "1", "0"], uid=0)            # never root's daemon
        with mock.patch.dict(os.environ, {}, clear=True), self.assertRaises(SystemExit):
            self.helper.main(["set", "1", "0"])                  # only through pkexec
        with self.assertRaises(SystemExit):
            self.run_helper(["set", "yes", "0"])
        with self.assertRaises(SystemExit):
            self.run_helper(["--user", "root", "set", "1", "1"])
        with mock.patch.object(adb, "usb_supported", return_value=False), \
                self.assertRaises(SystemExit):
            self.run_helper(["set", "1", "0"])


class ProfileTests(unittest.TestCase):
    def test_s9_plus_lists_adb(self):
        profile = json.loads((PACKAGE / "usr/share/galaxy-companion/devices/gts9pwifi.json").read_text())
        self.assertIn("adb", profile["features"])

    def test_agent_starts_with_the_session_without_enabling(self):
        drop_in = PACKAGE / "usr/lib/systemd/user/graphical-session.target.d/50-galaxy-companion-adb-agent.conf"
        self.assertIn("Wants=galaxy-companion-adb-agent.service", drop_in.read_text())
        unit = (PACKAGE / "usr/lib/systemd/user/galaxy-companion-adb-agent.service").read_text()
        self.assertIn("ConditionPathExists=/usr/libexec/gts9u-adbd/adbd", unit)


if __name__ == "__main__":
    unittest.main()
