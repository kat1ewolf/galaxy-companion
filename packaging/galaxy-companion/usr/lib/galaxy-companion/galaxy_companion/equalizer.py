# SPDX-License-Identifier: MIT
"""The speaker equalizer behind the Sound page.

The Galaxy Tab S9+ port tunes its speakers with a PipeWire filter graph, the
"Speakers" sink (gts9p-device: /usr/share/gts9p-audio/speakers.conf). That
graph has eight user bands, u1..u8, flat unless set. This module:

- keeps the choice in ~/.config/gts9p-audio/equalizer.json
    {"preset": "bass-boost", "gains": [8 x dB], "custom": [8 x dB]}
  where "gains" is what plays now; the port's WirePlumber script
  (gts9p-speaker-eq.lua) reads only that and applies it whenever the sink
  appears, at login or after an audio restart;
- changes the running sink at once with pw-cli. That needs no privileges:
  the sink belongs to the user's own PipeWire.

Each gain is held to MIN_DB..MAX_DB, here and in the WirePlumber script. The
graph's bass compressor and limiter come after these bands, and its 120 Hz
high-pass too, so no setting brings back sub-bass the speakers cannot take.
"""
import json
import math
import os
from pathlib import Path
import subprocess

GRAPH = Path('/usr/share/gts9p-audio/speakers.conf')
NODE = 'gts9p-speakers'
FREQUENCIES = (125, 250, 500, 1000, 2000, 4000, 8000, 16000)
MIN_DB, MAX_DB = -10.0, 6.0

BALANCED = 'balanced'
CUSTOM = 'custom'
# In the order the page lists them. Balanced is the tuning as measured
# against One UI; the others are shaped on top of it.
PRESETS = {
    BALANCED: (0, 0, 0, 0, 0, 0, 0, 0),
    'bass-boost': (6, 4, 1.5, 0, 0, 0, 0, 0),
    'smooth': (2, 1, 0, -1, -2, -3, -3, -2),
    'dynamic': (4, 2, -1, -2, 0, 2, 3, 3),
    'clear': (-2, -1, 0, 1, 3, 3, 2, 1),
    'treble-boost': (0, 0, 0, 0, 1, 3, 5, 6),
}
CHOICES = (*PRESETS, CUSTOM)
FLAT = (0.0,) * len(FREQUENCIES)


def available():
    """Only where the port ships the tuning graph."""
    return GRAPH.exists()


def settings_path():
    base = os.environ.get('XDG_CONFIG_HOME') or os.path.join(Path.home(), '.config')
    return Path(base) / 'gts9p-audio' / 'equalizer.json'


def clamp(value):
    try:
        value = float(value)
    except (TypeError, ValueError):
        return 0.0
    if math.isnan(value):
        return 0.0
    return max(MIN_DB, min(MAX_DB, value))


def _gains(values):
    values = list(values) if isinstance(values, (list, tuple)) else []
    values += [0.0] * (len(FREQUENCIES) - len(values))
    return tuple(clamp(v) for v in values[:len(FREQUENCIES)])


class Settings:
    def __init__(self, preset=BALANCED, custom=FLAT):
        self.preset = preset if preset in CHOICES else BALANCED
        self.custom = _gains(custom)

    @property
    def gains(self):
        if self.preset == CUSTOM:
            return self.custom
        return _gains(PRESETS[self.preset])

    def to_json(self):
        return {'preset': self.preset, 'gains': list(self.gains), 'custom': list(self.custom)}


def load(path=None):
    path = Path(path) if path else settings_path()
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return Settings()
    if not isinstance(data, dict):
        return Settings()
    return Settings(data.get('preset'), data.get('custom', FLAT))


def save(settings, path=None):
    path = Path(path) if path else settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(settings.to_json(), indent=1) + '\n')
    os.replace(tmp, path)


def props(gains):
    """The pw-cli Props for these gains."""
    params = []
    for index, gain in enumerate(_gains(gains), 1):
        for side in 'LR':
            params.append(f'"u{index}{side}:Gain" {gain:.2f}')
    return '{ params = [ ' + ' '.join(params) + ' ] }'


def apply(gains, runner=subprocess.Popen):
    """Change the running sink; False when that could not even be started
    (no pw-cli). The saved file still takes effect on the next start."""
    try:
        runner(['pw-cli', 'set-param', NODE, 'Props', props(gains)],
               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return False
    return True
