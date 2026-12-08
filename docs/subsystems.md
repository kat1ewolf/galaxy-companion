# Subsystems

The **Subsystems** page runs programs made for other systems. Each
subsystem is optional: nothing is installed on a clean system, and each one
is downloaded with dnf only when you press **Install**, and can be removed
again with **Uninstall**. Every change asks for an administrator's password.

| Subsystem | What it runs | With | Status |
|---|---|---|---|
| **x86 programs** | Linux programs built for Intel and AMD (x86 and x86-64) processors | [FEX-Emu](https://fex-emu.com/) | Available |
| Android apps | Android apps in their own windows | DroidLoom or Waydroid | Planned |
| Windows programs | Windows programs | Wine (on top of FEX for x86 Windows) | Planned |
| macOS programs | macOS command-line programs | [Darling](https://www.darlinghq.org/) | Planned |

The page appears where at least one subsystem can work: today, a 64-bit ARM
system with 4 KiB memory pages and dnf (Fedora).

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

## Adding a subsystem

A subsystem is a section in `subsystems.py` (packages, how to tell it is
installed and on, its settings), commands in the helper, a group on the
page, and a row in the table above. It must be removable without leaving
anything behind and must not change how native programs run.
