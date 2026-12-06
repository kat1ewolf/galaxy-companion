# SPDX-License-Identifier: MIT
"""The speakers' DSP protection, as the Developer page shows it.

The Galaxy Tab S9+ port's gts9p-speaker-protection service loads each
CS35L45 amplifier's protection firmware with the tablet's factory
calibration (sec_efs:/cirrus) and writes what it decided to
/run/gts9p-speaker-protection/status.json: "active", "not-found",
"implausible", "firmware-missing" or "error".  Whether the firmware really
uses the calibration it only says once audio has played: CAL_SET_STATUS 2
(applied), 1 (it fell back to its default), 0 (not yet known).  That is read
live from the ALSA controls, which needs no privileges.

Read-only: nothing here changes the speakers.
"""
import json
from pathlib import Path
import re
import subprocess

SERVICE = Path('/usr/libexec/gts9p-speaker-protection')
STATUS = Path('/run/gts9p-speaker-protection/status.json')
CARD = '0'
AMPS = ('Rear Left', 'Front Left', 'Rear Right', 'Front Right')

# Summary states.
WORKING = 'working'            # all four report the calibration applied
PENDING = 'pending'            # loaded; confirmed once sound has played
DEFAULT = 'default'            # a firmware fell back to its own calibration
NOT_FOUND = 'not-found'
IMPLAUSIBLE = 'implausible'
NOT_RUNNING = 'not-running'    # firmware missing, an error, or never run


def available():
    """Only where the port ships the protection service."""
    return SERVICE.exists()


def read_status(path=STATUS):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def resolve(names, amp, alg, full):
    """ALSA cuts control names to 44 characters, a different number of
    letters for each amplifier: take the one whose tail matches."""
    prefix = f'{amp} DSP1 Protection {alg} '
    best = None
    for name in names:
        if name.startswith(prefix):
            tail = name[len(prefix):]
            if full.endswith(tail) and (best is None or len(tail) > len(best) - len(prefix)):
                best = name
    return best


def _amixer(*args):
    try:
        return subprocess.run(['amixer', '-c', CARD, *args], capture_output=True,
                              text=True, timeout=3).stdout
    except (OSError, subprocess.SubprocessError):
        return ''


def _word(name):
    match = re.search(r': values=([0-9a-fx,]+)', _amixer('cget', f'name={name}'))
    if not match:
        return None
    return int(''.join(part[2:] for part in match.group(1).split(',')), 16)


def read_live():
    """{amp: {"set_status": int|None, "r_selected": int|None}}."""
    names = re.findall(r"name='([^']*)'", _amixer('controls'))
    live = {}
    for amp in AMPS:
        values = {}
        for key, full in (('set_status', 'CAL_SET_STATUS'), ('r_selected', 'CAL_R_SELECTED')):
            name = resolve(names, amp, 'cd', full)
            values[key] = _word(name) if name else None
        live[amp] = values
    return live


def summarise(status, live):
    """(state, detail) for the page."""
    if status is None:
        return NOT_RUNNING, 'the speaker protection service has not run'
    state = status.get('state')
    detail = status.get('detail', '')
    if state == 'not-found':
        return NOT_FOUND, detail
    if state == 'implausible':
        return IMPLAUSIBLE, detail
    if state != 'active':
        return NOT_RUNNING, detail
    reports = [live.get(amp, {}).get('set_status') for amp in AMPS]
    if any(report == 1 for report in reports):
        fallen = [amp for amp in AMPS if live.get(amp, {}).get('set_status') == 1]
        return DEFAULT, ', '.join(fallen)
    if all(report == 2 for report in reports):
        return WORKING, detail
    return PENDING, detail
