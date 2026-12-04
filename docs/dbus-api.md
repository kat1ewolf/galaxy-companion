# Galaxy Companion D-Bus API

**Status:** version 1. The interfaces marked *exists* are in the code
(`api.py`, tested by `scripts/test-dbus-api.py`). Those marked *planned* are the agreed design (see "Desktop
integrations" below). They are built in the order listed at the end, and this
document changes with them.

Galaxy Companion's session service (`galaxy-companion-hardware`, D-Bus
activated) is the one place that talks to the tablet's hardware for the
desktop. Everything a desktop might want to show or control goes through it:
- the fingerprint target
- the S Pen
- the charge limit
- the flashlight
- haptics
- and so on.

The Galaxy Companion window is one client, and each desktop integration is
another. No client reads sysfs or root-owned files itself.

## Conventions

| | |
|---|---|
| Bus | the **session** bus |
| Name | `io.github.agcarbajo.GalaxyCompanion.Hardware` (activatable) |
| Object | `/io/github/agcarbajo/GalaxyCompanion/Hardware` |
| Interfaces | `io.github.agcarbajo.GalaxyCompanion.<Area>1`; the trailing number is the interface version |
| Changes | `org.freedesktop.DBus.Properties.PropertiesChanged`, always with the new values |
| Missing hardware | the interface is still exported and its `Available` property is `false`; methods then fail with `…Error.NotAvailable` |
| Errors | `io.github.agcarbajo.GalaxyCompanion.Error.{NotAvailable, NotAuthorized, Busy, InvalidArgument, Failed}` |
| Privilege | changes that need root (charge limit, fast charge) go through the existing polkit helpers; the service never runs as root |
| Introspection | every interface is introspectable; `busctl --user introspect io.github.agcarbajo.GalaxyCompanion.Hardware /io/github/agcarbajo/GalaxyCompanion/Hardware` lists it |

Types are D-Bus signatures: `b` boolean, `u` uint32, `i` int32, `t` uint64,
`s` string, `as` array of strings, `(iiii)` a struct of four int32.

## io.github.agcarbajo.GalaxyCompanion.Hardware *(exists)*

The interface the service has today. It stays for compatibility; its
properties move into the versioned interfaces below as those are added.

| Member | Kind | Signature | Meaning |
|---|---|---|---|
| `TriggerMapping` | method | `s → b` | Run a configured button action by name |
| `Vibrate` | method | `u duration_ms, u magnitude → b` | One vibration pulse |
| `SetLedSignal` | method | `s name, b on → b` | Turn a notification-LED signal on or off |
| `PreviewLed` | method | `s rule → b` | Show an LED rule once |
| `BeginKeyboardCapture` / `FinishKeyboardCapture` | method | `→` / `→ s report` | Keyboard-cover diagnostics |
| `PenState` | property | `s` | Silo state: `docked`, `undocked`, `unknown` |
| `PenOrientation` | property | `s` | Edge the pen went into |
| `PenBattery` | property | `i` | Percent, `-1` unknown |
| `PenCharging` | property | `b` | |
| `PenBluetoothPaired` / `PenBluetoothConnected` / `PenPairingActive` | property | `b` | S Pen remote over Bluetooth |
| `KeyboardPresent`, `KeyboardModel`, `KeyboardName`, `RemappingAvailable`, `LastSpecialKey` | property | `b s s b s` | Keyboard cover |
| `ButtonActionsAvailable`, `BluetoothAvailable`, `GestureAvailable`, `HapticsAvailable` | property | `b` | Feature availability |

## io.github.agcarbajo.GalaxyCompanion.Device1 *(exists)*

| Member | Kind | Signature | Meaning |
|---|---|---|---|
| `Model` | property | `s` | e.g. `SM-X810` |
| `Name` | property | `s` | e.g. `Galaxy Tab S9+` |
| `Features` | property | `as` | The device profile's features (`spen`, `fingerprint`, `flashlight`, `charge-limit`, …) |
| `ApiVersion` | property | `u` | `1` |

## io.github.agcarbajo.GalaxyCompanion.Flashlight1 *(exists)*

The torch. Levels are on a 0–255 scale whatever the LED's own maximum; `0` is
off.

| Member | Kind | Signature | Meaning |
|---|---|---|---|
| `Available` | property | `b` | The device has a torch the session may drive |
| `Level` | property | `u` | Current level, read back from the LED (`0` = off) |
| `PreferredLevel` | property | `u` | The level `On` uses (1–255), remembered |
| `SetLevel` | method | `u level →` | Light at `level`, or off with `0`; also stores it as `PreferredLevel` when non-zero |
| `On` / `Off` / `Toggle` | method | `→` | Convenience |

## io.github.agcarbajo.GalaxyCompanion.Battery1 *(exists)*

| Member | Kind | Signature | Meaning |
|---|---|---|---|
| `ChargeLimitAvailable` | property | `b` | |
| `ChargeLimitEnabled` | property | `b` | |
| `ChargeLimit` | property | `u` | Percent the battery stops at |
| `ChargeLimitLevels` | property | `au` | Levels the hardware accepts |
| `SetChargeLimit` | method | `b enabled, u level →` | Through polkit (`…ChargeLimit` action) |
| `FastChargeAvailable` | property | `b` | |
| `FastCharge` | property | `b` | Fast charging allowed |
| `SetFastCharge` | method | `b enabled →` | Through polkit |

Battery percentage, status and health are UPower's, not this API's.

## io.github.agcarbajo.GalaxyCompanion.Pen1 *(exists)*

| Member | Kind | Signature | Meaning |
|---|---|---|---|
| `Available` | property | `b` | |
| `State` | property | `s` | `docked`, `nearby` (remote connected), `paired`, `unpaired`, `unavailable` |
| `Docked` | property | `b` | In the silo |
| `TipDirection` | property | `s` | Which way the pen's tip points in the silo, relative to the panel's natural orientation: `left`, `right`, or `""`. Turning it into a screen edge depends on the desktop's rotation, so integrations do that |
| `Battery` | property | `i` | Percent, `-1` unknown |
| `Charging` | property | `b` | |
| `RemoteConnected` | property | `b` | Bluetooth remote connected |
| `DockChanged` | signal | `b docked, s tip_direction` | Emitted on every insert/remove |
| `Button` | signal | `s gesture` | `single-press`, `double-press`, `long-press`, `swipe-left`…, `circle-clockwise`…; emitted for every S Pen gesture, whatever action it is mapped to |

## io.github.agcarbajo.GalaxyCompanion.Haptics1 *(exists)*

| Member | Kind | Signature | Meaning |
|---|---|---|---|
| `Available` | property | `b` | |
| `Vibrate` | method | `u duration_ms, u magnitude →` | One pulse: 1-1000 ms, magnitude 0-65535 |
| `KeyPress` | method | `→` | One on-screen-keyboard key press at the user's chosen strength |

## io.github.agcarbajo.GalaxyCompanion.DualBoot1 *(exists)*

Which system boots next, and switching, through the same polkit helpers as
the Galaxy Companion window (switching asks for the password unless the
owner turned that off).

| Member | Kind | Signature | Meaning |
|---|---|---|---|
| `Available` | property | `b` | The device has dual boot and the helpers are installed |
| `Systems` | property | `a(sssb)` | Saved systems: id, label, kind (`linux`/`android`), complete |
| `Running` | property | `s` | The system running now |
| `Next` | property | `s` | The system the boot partitions hold: the next restart starts it |
| `RebootModes` | property | `as` | `recovery`, `download` where the kernel supports them |
| `Refresh` | method | `→` | Read the boot partitions again (also done when the service starts) |
| `SwitchTo` | method | `s system, b reboot →` | Write that system's boot set; restart at once if `reboot` |
| `RebootInto` | method | `s mode →` | Restart into one of `RebootModes` |

## io.github.agcarbajo.GalaxyCompanion.FingerprintTarget1 *(exists)*

The under-display reader needs something on screen: a target over the sensor,
and while a capture runs the rest of the panel darkened (the panel's high
brightness mode is global). Only then may the driver raise brightness. Today
the GNOME overlay talks to the root broker (`io.github.agcarbajo.Gts9uFingerprintUI`,
system bus: `Pulse`, `Presented`) and reads `/run/gts9u-fingerprint/{active,light,last-release}`.
This interface wraps that protocol for every desktop. The broker and files
stay underneath, unchanged.

| Member | Kind | Signature | Meaning |
|---|---|---|---|
| `Available` | property | `b` | The device has an under-display reader |
| `SensorRect` | property | `(iiii)` | The sensor in the internal panel's pixels, panel orientation: x, y, width, height |
| `Active` | property | `b` | A verify or enrolment is running: show the target |
| `Illuminated` | property | `b` | The panel is in high brightness: keep the rest darkened |
| `SetTargetVisible` | method | `b visible →` | The claiming integration's target is (not) on screen. The service then holds the broker's availability lease for it (renewed every 0.5 s) |
| `LightRequested` | signal | `t token` | Capture is about to start: darken everything but the target, and once that frame is **on screen** call `Presented(token)` |
| `LightReleased` | signal | `→` | High brightness is ending: start restoring the screen |
| `Presented` | method | `t token →` | The darkening frame for `token` has been presented; forwarded to the broker |
| `ClaimTarget` | method | `s integration →` | An integration takes the drawing role; fails with `Busy` if another connection holds it. The claim ends with `ReleaseTarget` or when the caller leaves the bus |
| `ReleaseTarget` | method | `→` | |
| `Owner` | property | `s` | The integration drawing now (`gnome-shell`, `fallback`, …) or `""` |
| `FallbackEnabled` | property, read/write | `b` | Whether the generic overlay may draw when no integration claims the target (Galaxy Companion setting; default on) |

### Who draws the target

1. A desktop integration that can draw it calls `ClaimTarget` (and again
   whenever the service restarts). On GNOME this is the Shell extension.
   Because it already speaks to the broker itself, it only claims, and never
   calls `SetTargetVisible` or `Presented` here. At the greeter, where there is
   no session service, it draws without claiming.
2. If nobody owns that name when `Active` becomes true and `FallbackEnabled` is
   true, the service starts the generic overlay (`galaxy-companion-fingerprint-overlay`,
   retried at most every 10 s:
   GTK 4 with `gtk4-layer-shell`, presentation feedback via `wp_presentation`).
   It claims the target as `fallback`.
3. If `FallbackEnabled` is false and no integration has claimed it, nothing is
   drawn. Fingerprint authentication still works in principle, but the user
   sees no target, and captures may be dim.

An integration that leaves the bus (crash, logout) loses its claim
automatically. Only the claiming connection may call `SetTargetVisible`,
`Presented` and `ReleaseTarget`; others get `NotAuthorized`.

Profiles carry the geometry: `"fingerprint": {"sensor_rect": [x, y, w, h],
"hbm": "<sysfs attribute>"}`.

### Timing rules

- Never call `Presented` before the darkening is actually on screen: the
  driver raises global high brightness as soon as it arrives. If the frame is
  only queued, the whole panel flashes.
- A `Presented` for an old token is ignored. The driver gives up on a request
  after one second, and the capture then fails instead of flashing.

## Desktop integrations

- **GNOME** (exists, to be moved onto this API): the Shell extensions for the
  quick-settings tiles (dual boot, flashlight), the S Pen dock popup, the
  on-screen keyboard haptics and the fingerprint target.
- **Hyprland and other wlroots desktops, KDE Plasma** (planned): integrations
  of their own where they make sense. The fingerprint target falls back to the
  generic overlay.
- **Lock screens.** A wlroots lock screen (hyprlock, swaylock) owns the whole
  output through `ext-session-lock`, so the target there needs support in the
  locker. That is part of the Hyprland work.

## State of the work

Done (version 1): `Device1`, `Flashlight1`, `Battery1`, `Pen1`,
`FingerprintTarget1`, `Haptics1`, `DualBoot1`, all tested on a private bus
(`scripts/test-dbus-api.py`). The GNOME S Pen dock, the flashlight tile and the dual-boot
tile use `Pen1`, `Flashlight1` and `DualBoot1`; the GNOME fingerprint overlay claims the target. The
generic overlay's geometry and handshake are tested without a compositor
(`scripts/test-fingerprint-overlay.py`); it has not yet run on a layer-shell
desktop.

The Galaxy Companion window is a client too (`hardware.ApiInterface`): its
Flashlight page and its charge-limit and fast-charging switches go through
`Flashlight1` and `Battery1`, and follow changes other programs make. Without
the service they fall back to their own modules. The window's Dualboot page
still reads the boot status itself, because it shows more than `DualBoot1`
does (storage use, the password setting).

Next:
- Try switching through `DualBoot1` on the tablet (the dual-boot tile now
  does it). The on-screen keyboard haptics extension stays on its own
  low-latency system service (`KeyboardFeedback`), which also works at the
  lock screen.
- Retire the old `Hardware` properties once nothing reads them.
- Run the generic overlay on Hyprland and check the output rotation and the
  timing.
