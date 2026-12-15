# Subsystems

The **Subsystems** page runs programs made for other systems. Each
subsystem is optional: nothing is installed on a clean system, and each one
is downloaded with dnf only when you press **Install**, and can be removed
again with **Uninstall**. Every change asks for an administrator's password.

| Subsystem | What it runs | With | Status |
|---|---|---|---|
| **x86 programs** | Linux programs built for Intel and AMD (x86 and x86-64) processors | [FEX-Emu](https://fex-emu.com/) | Available |
| **Android apps** | Android apps in their own windows | [Droidloom](https://github.com/denialwm/droidloom) | Available |
| Windows programs | Windows programs | Wine (on top of FEX for x86 Windows) | Planned |
| macOS programs | macOS command-line programs | [Darling](https://www.darlinghq.org/) | Planned |

The page appears where at least one subsystem can work: x86 programs need a
64-bit ARM system with 4 KiB memory pages and dnf (Fedora); Android apps
need a 64-bit ARM or x86-64 system with dnf and the kernel's Binder driver.

## x86 programs (FEX)

Once installed and on, an x86 or x86-64 Linux program starts exactly like a
native one: run it from a terminal, double-click it, or open an AppImage.
Behind it, the kernel hands the program to FEX (through `binfmt_misc`),
which translates its instructions to ARM as it runs and takes its libraries
from an x86-64 Fedora root filesystem.

### What it installs

| Package | What it is | Size |
|---|---|---|
| `fex-emu` | The emulator, and its `binfmt_misc` entries | ~10 MB |
| `fex-emu-rootfs-fedora` | The x86-64 Fedora libraries x86 programs run with (an EROFS image) | ~1.8 GB |
| `fex-emu-thunks` | Bridges from x86 programs to the tablet's own graphics and sound libraries | ~6 MB |

About 1 GB is downloaded. Galaxy Companion also writes FEX's global
configuration, `/usr/share/fex-emu/Config.json`, and is the only thing
that writes it.

### Settings

- **Run x86 programs automatically** (on after installing). Off, x86
  programs no longer start; FEX stays installed. Fedora's QEMU user
  emulation (installed for containers, `qemu-user-static-x86`) registers
  for the same programs and would otherwise run them; while x86 support is
  on, its x86 entries are masked in `/etc/binfmt.d` (files marked
  `# Galaxy Companion subsystems`) and turned off, and turning x86 support
  off or removing it gives them back.
- **Memory ordering.** x86 processors keep memory accesses in the order a
  program makes them; ARM processors do not, so FEX adds the ordering:
  - *Standard* (default, FEX's own): ordinary memory accesses ordered.
    Right for nearly every program.
  - *Strict*: vector and bulk-copy accesses ordered too. For programs that
    crash or misbehave under Standard. Slower.
  - *Fast*: no ordering. The quickest, and can break multithreaded programs.
- **Graphics drivers.**
  - *x86 drivers (emulated)* (default): the x86 Mesa drivers in the root
    filesystem, which include the Adreno ones, emulated like the rest of
    the program. Most compatible.
  - *Tablet's drivers*: FEX's thunks pass OpenGL and Vulkan calls to the
    tablet's own native drivers. Faster for games and 3D.
- **Storage used**: what the three packages take on disk.

Changes apply to x86 programs started afterwards; running ones keep their
settings until restarted (the helper stops FEX's per-user server so the next
program starts it with the new configuration).

### Limits

- **Speed.** Light programs feel native; heavy ones run slower than on an
  x86 machine, more so when multithreaded (the memory-ordering cost).
- **AVX.** Programs that require AVX or AVX2 (built for x86-64-v3) do not
  run: FEX needs 256-bit SVE for them, and this processor has 128-bit SVE.
  Distributions' generic builds (x86-64 or -v2) work.
- **No x86 kernel code**: drivers, kernel modules and anti-cheat cannot run.
- Windows programs need the Windows subsystem (Wine), not this one.

### Under the hood

The page reads its state without privileges (`subsystems.py`): whether the
packages are installed (`rpm -q`), whether `FEX-x86_64` is registered and
not masked, and the settings in `Config.json`. Changes go through
`pkexec /usr/libexec/galaxy-companion-subsystems`:

```
galaxy-companion-subsystems install x86
galaxy-companion-subsystems uninstall x86
galaxy-companion-subsystems enable x86
galaxy-companion-subsystems disable x86
galaxy-companion-subsystems configure x86 <standard|strict|fast> <emulated|host>
```

The polkit action is `io.github.agcarbajo.GalaxyCompanion.subsystems`
(administrator, remembered briefly). Tests: `scripts/test-subsystems.py`.

## Android apps (Droidloom)

Droidloom runs Android's own system (Android 17: ART, Binder, Zygote,
system_server) directly on the tablet's kernel, in its own namespaces, and
shows each Android app in its own window on the desktop, rendered by the
tablet's Adreno GPU. It is not a virtual machine: apps run at native speed.

Once installed and on:

- **Android apps appear in the app grid** like any other app, with their
  own names and icons. Opening one starts Android if it is not running
  (about 30 seconds the first time).
- **Opening an APK file installs it** (double-click it in Files, or open it
  from a browser download). Progress and the result show as a
  notification. If the Android subsystem is not installed, or is turned off,
  opening an APK asks whether to install it or turn it on first, and then
  installs the APK.
- Android's **notifications** appear as desktop notifications, the
  **clipboard** is shared both ways, **links** open in the right app on
  either side, Android media players show in GNOME's **media controls**, and
  Android's Download, Pictures, Documents, Music and Movies are your own
  folders. Sound goes through PipeWire; the microphone stays off until
  allowed. (All of this is Droidloom's own integration.)
- An **Android apps** page appears in Galaxy Companion.

### Settings

- **Allow Android apps** (on after installing). Off, Droidloom's system
  service is masked: Android cannot start, app grid entries do nothing, and
  APKs offer to turn it back on. Android and its storage stay installed.
- **Google services** (off unless chosen when installing). Google Play
  Store, Play services and the Google Services Framework (about 450 MB,
  Droidloom's `droidloom-gapps`). Droidloom can only give Google services to
  Android storage it has never started on, so they are best chosen in the
  install dialog. Changing the setting after Android has been used means
  **starting Android over**: its current storage (apps, data, accounts) is
  moved aside to `/var/lib/droidloom/users/<uid>/data-before-google-apps-…`,
  not deleted, and Android starts with empty storage. Delete that folder
  (as root) once you no longer need it.
- **Start Android at login** (off). Off, Android starts when an Android
  app or an APK is opened, and uses no memory or battery until then; stop it
  again on the Android apps page. On, it starts with the desktop session
  (Droidloom's `droidloom.service` user unit).
- **Android alarms wake the tablet** (off). Android apps schedule wakeups
  for timed notifications, reminders and sync. On, they wake the tablet from
  sleep on time, as on an Android tablet. Off, only alarm clocks
  (`setAlarmClock`) wake it, and the rest run when you next wake it. Under
  GNOME Android gets no display power hint, so nothing sends the tablet back
  to sleep after such a wake: on, a sleeping tablet can stay awake on
  battery (2026-12-08: woken by Android alarms every few minutes, awake for
  hours). The port's Droidloom build reports the tablet as
  `tablet-alarm-clocks` unless `/etc/droidloom/host-wake-alarms` says `all`
  (`packaging/droidloom/patches/0002`); it applies when Android next starts.
- **App size** (Droidloom's default, "Largest"). How big Android draws its
  text and controls, from Smallest to Largest: 112, 128, 144, 160, 192 or 230
  dots per inch per unit of the display's scale, written as `dpiPerScale`
  to `~/.config/droidloom/density-v1.json` (any per-display `outputs` stay).
  Droidloom's presenter watches that file, so open windows change at once,
  and Android need not be running (`droidloomctl dpi` would start it).
  "Same as the desktop" is 160, Android's baseline: an Android dp is one of
  GNOME's logical pixels.  Droidloom's 230 is sized for phones and draws
  everything about 1.4 times larger on a tablet.
- **Storage used**: what Droidloom's packages take on disk (Android's own
  storage is not counted).

### Android apps page

The Android apps page manages the apps the way Android's app settings do:

- **Android**: whether it is running, with a button to start or stop it
  (stopping closes every Android window and frees its memory).
- **Apps**: the apps you installed, with **Show system apps** for Android's
  own apps that have an app grid entry. Choosing one opens its details:
  - **Open**, **Force Stop** and **Uninstall**;
  - **Storage**: app size, user data and cache (data and cache sizes
    appear once Android has measured them, which it does periodically),
    and **Clear Data**;
  - **Permissions**: the app's runtime permissions (camera, location,
    notifications...), each with a switch; permissions the system grants by
    itself are shown but cannot be changed;
  - **Open in Android Settings**: Android's own app info screen, in a
    window, for everything else (defaults, battery, notifications per
    channel...).

The page talks to Android through Droidloom's private adb connection
(`10.177.0.2:5555`, authorised with your own `~/.android/adbkey`), so it
needs no administrator password.

### What it installs

| Package | What it is | Size |
|---|---|---|
| `droidloom-runtime` | Droidloom's programs (supervisor, window presenter, audio, GPU and device bridges) | ~35 MB |
| `droidloom-image` | Droidloom's Android components and vendor image | ~1.2 GB |
| `droidloom-base` | Android's system, system_ext and product images | ~1.4 GB |
| `droidloom-gapps` | Google apps (optional) | ~630 MB |

About 900 MB is downloaded (450 MB more with Google services). Android's
storage lives in `/var/lib/droidloom/users/<uid>/data`. **Uninstall** keeps
it for a later installation; **Uninstall and Erase** deletes it too.

These packages are Droidloom's own aarch64 release, converted to RPMs by
the port (`scripts/build-droidloom-rpms.sh` in the port repository), the
same way Droidloom makes its x86_64 Fedora packages. Droidloom's programs
that detect the GPU are rebuilt from the same release with one patch
(`packaging/droidloom/patches`): mainline kernels with
`msm.separate_gpu_kms=1`, as this tablet's, name the Adreno render device
`adreno`, which Droidloom did not recognise.

### Limits

- Droidloom is a preview, and its integration targets desktops and its own
  phones. On this tablet there is **no camera** for Android apps (Droidloom
  bridges cameras only on its Phonewave phones), and no telephony or NFC.
- **Typing** uses GNOME's own on-screen keyboard (or the cover keyboard);
  Android keyboard apps are not supported. **Fingerprint** prompts in
  Android apps use the fingers enrolled on the tablet.
- Apps that check for a certified device (some banking apps, streaming in
  HD, contactless payments) can refuse to run, with or without Google
  services.
- Split APK bundles (`.apks`, `.apkm`, `.xapk`) are not plain APKs and
  cannot be installed by opening them.
- Droidloom is set up for one desktop user. Another user sees "Installed for
  another user".

### Under the hood

The Subsystems page reads Droidloom's state without privileges: the
packages (`rpm -q`), whether `droidloomd.service` is masked, and Droidloom's
cell (`/etc/droidloom/cell.json`: which user it is set up for, and
`gapps_dir` once Android uses Google apps). Changes go through the same
helper:

```
galaxy-companion-subsystems install android [--gapps]
galaxy-companion-subsystems uninstall android [--erase-data]
galaxy-companion-subsystems enable android
galaxy-companion-subsystems disable android
galaxy-companion-subsystems gapps android on|off [--fresh-storage]
galaxy-companion-subsystems alarms android on|off
```

`install` runs Droidloom's own per-user setup for the user who asked
(`droidloom-package-helper setup`), without Droidloom's "start at every
login": Android starts when an app is opened. `gapps` exits with status 4
when Android has already used its storage and the change needs
`--fresh-storage`. The Android apps page (`android_apps.py`) uses
`droidloomctl` (start, stop, launch, the app catalog) and `adb shell`
(`pm`, `am`, `dumpsys`). APK files open with
`/usr/libexec/galaxy-companion-install-apk`, made their default handler by
`/etc/xdg/gnome-mimeapps.list`. Tests: `scripts/test-android-apps.py`.

## Adding a subsystem

A subsystem is a section in `subsystems.py` (packages, how to tell it is
installed and on, its settings), commands in the helper, a group on the
page, and a row in the table above. It must be removable without leaving
anything behind and must not change how native programs run.
