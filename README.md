# Galaxy Companion

Native GNOME settings app for Samsung Galaxy tablets and phones running a
mainline Linux kernel. Its main target is the
[Fedora port for the Galaxy Tab S9+ Wi-Fi](https://github.com/kat1ewolf/fedora-galaxy-tab-s9-plus).

![galaxy companion](docs/companion.png)

It shows a page for each piece of hardware the device has, and a home page
with the device name, model, processor and memory:

- **S Pen:** pairing, battery, button actions, air gestures and an
  air-pointer mouse mode;
- **Sound & vibration:** a speaker equalizer with presets, and notification
  vibration;
- **Fingerprint:** enrolment with progress, deletion and recognition tests,
  shared with GNOME Settings and the login screen;
- **Battery:** live readings from the fuel gauge and charger, a charge limit
  and, where the charger driver allows it, a fast-charging switch;
- **Dualboot:** restart into Android, Recovery or Download Mode;
- **Sensors**, **Flashlight**, **LED** and **Cover keyboard** where the
  device has them;
- **GNOME:** the shell extensions (Dual boot tile, flashlight, S Pen dock)
  and on-screen keyboard vibration;
- **Developer:** adb debugging over USB and Wi-Fi, sleep mode and speaker
  protection status.
- **Subsystems:** optional support for programs made for other systems,
  downloaded on request: x86 Linux programs with FEX, and Android apps with
  Droidloom, with an **Android apps** page to manage them
  ([docs/subsystems.md](docs/subsystems.md)).

## Compatible devices

- Galaxy Tab S9+ Wi-Fi (SM-X810)
- Galaxy S9+ (SM-G965F)

Other devices run with the features that can be detected without a profile.

## Installing and updating

On the Galaxy Tab S9+ port, Galaxy Companion is part of the image and
updates with the rest of the system through dnf (`sudo dnf upgrade`, or GNOME
Software) from the port's signed repository. To build the RPM yourself, use
the port repository's `scripts/build-rpms.sh galaxy-companion`.

## Dual boot

On devices where Android and Linux are installed side by side, Galaxy
Companion and the **Dualboot** Android app in [`android/dualboot`](android/dualboot)
restart into either system from the other. Each system saves its own boot
partitions: after installing Linux, start it once, then open the app on
Android. See [docs/dual-boot.md](docs/dual-boot.md).

Download the Dualboot APK from the
[latest release](https://github.com/kat1ewolf/galaxy-companion/releases/latest)
and grant it root. It updates itself from the signed APK in the same
releases.

## Adding a device

Each supported device has a small JSON profile describing its hardware. To
add yours, see [docs/device-profiles.md](docs/device-profiles.md), and
[docs/dual-boot.md](docs/dual-boot.md#adding-a-device) for dual boot.

## License

MIT.

## Credits

Galaxy Companion began as Tab Companion, part of
[agcarbajo's](https://github.com/agcarbajo)
[Ubuntu port for the Galaxy Tab S9 Ultra](https://github.com/agcarbajo/ubuntu-galaxy-tab-s9-ultra).
The air-pointer concept is inspired by
[PenMouse S](https://github.com/jojczak/PenMouseS) by
[Jakub J](https://github.com/jojczak).
