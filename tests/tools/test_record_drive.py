"""tools/record_drive.py's search for dropouts (P5-T13v): a recording that falls silent for a moment where the mixer's
own sound was smooth is found; a clean recording, late by the sound card's delay, has none."""
import numpy as np

from tools.record_drive import RATE, dropouts


def _hum(seconds=3.0):
    t = np.arange(int(RATE * seconds)) / RATE
    mono = (0.2 * np.sin(2 * np.pi * 110 * t)).astype(np.float32)
    return np.stack([mono, mono], axis=1)


def test_a_clean_recording_has_no_dropouts():
    mixed = _hum()
    recorded = np.concatenate([np.zeros((1500, 2), np.float32), mixed])   # the card's delay
    assert dropouts(np.ones(len(mixed), bool), recorded, mixed) == []


def test_a_moment_of_silence_is_found_where_it_was():
    mixed = _hum()
    recorded = np.concatenate([np.zeros((1500, 2), np.float32), mixed])
    at = int(1.5 * RATE)
    recorded[1500 + at:1500 + at + 256] = 0.0   # the card ran dry for a block
    [found] = dropouts(np.ones(len(mixed), bool), recorded, mixed)
    assert abs(found - 1.5) < 0.02   # its start or its end, where the jump is


def test_the_edges_of_other_sounds_are_not_counted():
    mixed = _hum()
    at = int(1.0 * RATE)
    mixed[at:at + 100] += 0.5   # a click: sharp edges of its own
    recorded = np.concatenate([np.zeros((1500, 2), np.float32), mixed])
    hum_only = np.ones(len(mixed), bool)
    hum_only[at:at + 100] = False
    assert dropouts(hum_only, recorded, mixed) == []
