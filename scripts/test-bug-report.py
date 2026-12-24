#!/usr/bin/python3
# SPDX-License-Identifier: MIT
"""galaxy-companion-bug-report: redaction and the area list, without root."""
import importlib.machinery
import importlib.util
from pathlib import Path
import sys
from unittest import mock

ROOT = Path(__file__).resolve().parents[1] / "packaging/galaxy-companion"
loader = importlib.machinery.SourceFileLoader("bugreport", str(ROOT / "usr/libexec/galaxy-companion-bug-report"))
spec = importlib.util.spec_from_loader("bugreport", loader)
br = importlib.util.module_from_spec(spec)
loader.exec_module(br)

ctx = {"uid": 1000, "gid": 1000, "user": "kestrel", "home": "/home/kestrel"}
with mock.patch.object(br.Redactor, "_ssids", return_value={"Home Net 5G", "Café"}), \
        mock.patch.object(br.Redactor, "_serials", return_value={"R52W1234ABC"}), \
        mock.patch.object(br.socket, "gethostname", return_value="tabby.local"):
    r = br.Redactor(ctx)
text = ("connected to Home Net 5G (bssid 3C:7C:3F:12:34:56) and Café\n"
        "again 3c:7c:3f:12:34:56, other aa-bb-cc-dd-ee-ff, broadcast ff:ff:ff:ff:ff:ff\n"
        "/home/kestrel/.config on tabby, androidboot.serialno=R52W1234ABC serial_number: XYZ999\n"
        "lan 192.168.50.211 wan 8.8.8.8 v6 2001:4860:4860::8888 fe80::1 psk=hunter2\n"
        "kestrelish stays; time 12:34:56 stays\n")
out = r(text)
for gone in ("Home Net 5G", "Café", "3C:7C", "aa-bb", "kestrel/", "tabby", "R52W1234ABC", "XYZ999",
             "8.8.8.8", "2001:4860", "hunter2"):
    assert gone not in out, (gone, out)
for kept in ("<wifi-", "<mac-1>) and", "again <mac-1>", "ff:ff:ff:ff:ff:ff", "192.168.50.211", "fe80::1",
             "kestrelish", "12:34:56", "/home/<user>/"):
    assert kept in out, (kept, out)
assert set(br.AREAS) >= {"wifi", "bluetooth", "boot", "fingerprint", "audio", "usb", "sleep", "screen", "sensors"}
plan = br.collect(ctx)
assert set(plan) == {"always"} | set(br.AREAS), set(plan) ^ ({"always"} | set(br.AREAS))
assert any(name == "packages.txt" for name, _ in plan["always"])
print("test-bug-report: ok")
