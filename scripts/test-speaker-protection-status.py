#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""What the Developer page says about the speakers' DSP protection, for each
outcome of the port's gts9p-speaker-protection service."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] /
                       "packaging/galaxy-companion/usr/lib/galaxy-companion"))
from galaxy_companion import speaker_protection as sp  # noqa: E402

ACTIVE = {"state": "active", "detail": "calibration applied to all four amplifiers"}


def live(*reports):
    return {amp: {"set_status": r, "r_selected": 8640 if r == 2 else 7370}
            for amp, r in zip(sp.AMPS, reports)}


class Summary(unittest.TestCase):
    def test_working_when_all_four_report_applied(self):
        self.assertEqual(sp.summarise(ACTIVE, live(2, 2, 2, 2))[0], sp.WORKING)

    def test_pending_until_sound_has_played(self):
        self.assertEqual(sp.summarise(ACTIVE, live(0, 0, 0, 0))[0], sp.PENDING)
        self.assertEqual(sp.summarise(ACTIVE, live(2, 2, None, 2))[0], sp.PENDING)

    def test_default_names_the_speakers_that_fell_back(self):
        state, detail = sp.summarise(ACTIVE, live(2, 1, 2, 1))
        self.assertEqual(state, sp.DEFAULT)
        self.assertEqual(detail, "Front Left, Front Right")

    def test_service_outcomes(self):
        self.assertEqual(sp.summarise({"state": "not-found", "detail": "x"}, {})[0], sp.NOT_FOUND)
        state, detail = sp.summarise({"state": "implausible", "detail": "Rear Left: odd"}, {})
        self.assertEqual((state, detail), (sp.IMPLAUSIBLE, "Rear Left: odd"))
        for failed in ("firmware-missing", "error"):
            self.assertEqual(sp.summarise({"state": failed, "detail": "x"}, {})[0], sp.NOT_RUNNING)
        self.assertEqual(sp.summarise(None, {})[0], sp.NOT_RUNNING)

    def test_status_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "status.json"
            self.assertIsNone(sp.read_status(path))
            path.write_text('{"state": "active", "detail": "ok"}')
            self.assertEqual(sp.read_status(path)["state"], "active")
            path.write_text("not json")
            self.assertIsNone(sp.read_status(path))

    def test_truncated_control_names(self):
        names = ["Front Right DSP1 Protection cd AL_SET_STATUS",
                 "Front Right DSP1 Protection cd AL_R_SELECTED"]
        self.assertEqual(sp.resolve(names, "Front Right", "cd", "CAL_SET_STATUS"), names[0])
        self.assertEqual(sp.resolve(names, "Front Right", "cd", "CAL_R_SELECTED"), names[1])
        self.assertIsNone(sp.resolve(names, "Rear Left", "cd", "CAL_SET_STATUS"))


if __name__ == "__main__":
    unittest.main()
