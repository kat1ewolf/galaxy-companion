# Factory reset

**Dualboot → Factory reset → Erase…** erases every user's data and starts
again from GNOME's first-time setup, without reinstalling the system or
needing a recovery. It asks for confirmation, then an administrator's
password (every time; polkit action
`io.github.agcarbajo.GalaxyCompanion.factory-reset`).

## What happens

1. `pkexec galaxy-companion-factory-reset schedule` writes
   `/var/lib/galaxy-companion/factory-reset` and restarts. It refuses if
   GNOME Initial Setup is missing, since nobody could then create an account.
2. At the next boot `galaxy-companion-factory-reset.service` runs before the
   login screen, NetworkManager, Bluetooth, fprintd and AccountsService, and
   erases:
   - every regular account (UID 1000–59999) with its home folder, mail and
     cron jobs;
   - saved network connections (Wi-Fi passwords included);
   - Bluetooth pairings (the adapter's own settings stay);
   - enrolled fingerprints, adb approvals, the Tailscale login, account
     pictures and settings, Galaxy Companion's per-device settings and the
     password-free dual-boot rule;
   - the system journal and crash dumps.
3. With no account left, GDM starts GNOME Initial Setup.

The marker stays until the erase has finished, so a reset interrupted by a
power loss completes on the next boot; after three attempts it gives up
rather than loop. The log is `/var/log/galaxy-companion-factory-reset.log`.

## What stays

The installed system and software (including subsystems), this device's own
calibration and firmware, the dual-boot boot sets (the way back to Android)
and the kernel's saved previous boot set. A reset is not a reinstall:
software installed with dnf remains. To return to the exact image, flash
the installation ZIP from TWRP.

Tests: `scripts/test-factory-reset.py`; the erase itself was checked in a
Fedora 45 container with two accounts and every kind of data above.
