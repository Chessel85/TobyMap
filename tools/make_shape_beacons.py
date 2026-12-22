r"""The four beacons of shape mode's drive round the edge, each a sound of its own (P6-T38; TCH-5, SON-6).

tools/make_placeholder_sounds.py writes them into the sounds folder. They differ in kind, not only in pitch, so each is
known at once: north is a bell, east two knocks on wood, south a deep drum and west a short buzz. They are made, not
recorded, so they are under the same GPL-3.0 licence as the code.
"""
from __future__ import annotations

import numpy as np

from make_beacon_samples import RATE, whump


def _ends(x: np.ndarray, rise_s: float = 0.002, fall_s: float = 0.01) -> np.ndarray:
    """No click at either end."""
    a, b = int(RATE * rise_s), int(RATE * fall_s)
    x[:a] *= np.linspace(0, 1, a)
    x[-b:] *= np.linspace(1, 0, b)
    return x


def bell() -> np.ndarray:
    """North: a small, clear bell, its partials out of tune with each other as a bell's are, ringing on."""
    t = np.arange(int(RATE * 0.38)) / RATE
    partials = ((1.0, 1.0, 0.16), (2.76, 0.6, 0.08), (5.4, 0.3, 0.04))
    return _ends(sum(level * np.sin(2 * np.pi * 1050 * ratio * t) * np.exp(-t / decay)
                     for ratio, level, decay in partials))


def knocks() -> np.ndarray:
    """East: two quick, dry knocks on wood."""
    t = np.arange(int(RATE * 0.06)) / RATE
    one = _ends((np.sin(2 * np.pi * 620 * t) + 0.5 * np.sin(2 * np.pi * 1490 * t)) * np.exp(-t / 0.012), 0.001)
    return np.concatenate([one, np.zeros(int(RATE * 0.05)), one])


def drum() -> np.ndarray:
    """South: one deep drum beat, with overtones enough for a laptop's speakers."""
    return whump(130, 60, 0.35, 0.1, overtone=0.6, knock=0.5)


def buzz() -> np.ndarray:
    """West: a short, steady buzz, like a reed."""
    t = np.arange(int(RATE * 0.22)) / RATE
    tone = sum(np.sin(2 * np.pi * 280 * n * t) / n for n in range(1, 13))
    return _ends(tone * (0.65 + 0.35 * np.sin(2 * np.pi * 32 * t)), 0.01, 0.03)


# The bell and the buzz lie where the ear is keenest, so they are made quieter to sound as loud as the others.
SOUNDS = {"beacon_north": (bell, 0.35), "beacon_east": (knocks, 0.5), "beacon_south": (drum, 0.6),
          "beacon_west": (buzz, 0.3)}


def make(event: str) -> np.ndarray:
    sound, peak = SOUNDS[event]
    x = sound()
    return (x / np.abs(x).max() * peak).astype(np.float32)
