r"""The beacons of shape mode's drives round the edge, the four compass ones and the one to follow (P6-T40), each a loop with a character of its own (P6-T38, P6-T39;
TCH-5, SON-6).

tools/make_placeholder_sounds.py writes them into the sounds folder. They sound without a break, so where the beacon
is can be heard at every moment, and each swells and shimmers slowly, so it is not one flat tone. North is a singing
glass, east a soft wooden roll, south a deep throb and west a gentle reed. The one to follow is a chord with a soft
rush of air in it, as a sound with many pitches at once is the easiest to place. They are made, not recorded, so they are
under the same GPL-3.0 licence as the code.

Every tone and every swell goes round a whole number of times in LOOP_S, so the end runs into the start.
"""
from __future__ import annotations

import numpy as np

from make_beacon_samples import RATE

LOOP_S = 5
T = np.arange(RATE * LOOP_S) / RATE
LEVEL = 0.12   # each loop's loudness, before the weights in SOUNDS


def _tone(hz: float, phase: float = 0.0) -> np.ndarray:
    return np.sin(2 * np.pi * round(hz * LOOP_S) / LOOP_S * T + phase)


def _swell(seed: int, depth: float) -> np.ndarray:
    """A slow, uneven rise and fall between 1 - depth and 1."""
    rng = np.random.default_rng(seed)
    x = sum(np.sin(2 * np.pi * k / LOOP_S * T + rng.uniform(0, 2 * np.pi)) for k in (1, 2, 3, 5))
    return 1.0 - depth * (x - x.min()) / (x.max() - x.min())


def glass() -> np.ndarray:
    """North: a few pure high notes, each fading up and down in its own time."""
    notes = ((523.2, 1.0), (784.0, 0.7), (1046.6, 0.5), (1568.0, 0.25))
    return sum(level * (_tone(hz, i) + 0.5 * _tone(hz + 0.8, 2 * i)) * _swell(10 + i, 0.6)
               for i, (hz, level) in enumerate(notes))


def roll() -> np.ndarray:
    """East: soft knocks on wood, about 11 a second and uneven in strength, over a quiet hum of the same wood."""
    rng = np.random.default_rng(3)
    out = 0.12 * (_tone(410) + 0.6 * _tone(615)) * _swell(4, 0.4)
    t = np.arange(int(RATE * 0.12)) / RATE
    knock = (np.sin(2 * np.pi * 410 * t) + 0.5 * np.sin(2 * np.pi * 1010 * t)) * np.exp(-t / 0.03)
    knock[:44] *= np.linspace(0, 1, 44)
    knock[-441:] *= np.linspace(1, 0, 441)
    count = 11 * LOOP_S
    for k in range(count):
        start = int((k + rng.uniform(-0.12, 0.12)) * len(T) / count)
        out[(start + np.arange(len(knock))) % len(T)] += knock * rng.uniform(0.5, 1.0)
    return out


def throb() -> np.ndarray:
    """South: a deep note with a slow pulse, and overtones enough for a laptop's speakers."""
    notes = ((98, 1.0), (147, 0.6), (196, 0.6), (294, 0.4), (392, 0.2))
    return sum(level * _tone(hz, i) for i, (hz, level) in enumerate(notes)) * (
        0.75 + 0.25 * np.sin(2 * np.pi * 2 * T)) * _swell(5, 0.3)


def reed() -> np.ndarray:
    """West: two reeds a little out of tune with each other, so the buzz slowly comes and goes."""
    return sum((_tone(262 * n, n) + 0.7 * _tone(262 * n + 0.4 * n, 2 * n)) / n ** 1.2 for n in range(1, 10)) * _swell(6, 0.3)


def rush() -> np.ndarray:
    """The beacon to follow: a soft chord, and air from 500 to 5,000 Hz, which goes round as the loop does."""
    rng = np.random.default_rng(7)
    hz = np.fft.rfftfreq(len(T), 1 / RATE)
    band = np.where((hz > 500) & (hz < 5000), 1.0 / np.maximum(hz, 1.0) ** 0.5, 0.0)
    air = np.fft.irfft(band * np.exp(1j * rng.uniform(0, 2 * np.pi, len(hz))), len(T))
    chord = sum((_tone(f, n) + 0.5 * _tone(2 * f, n + 1) + 0.25 * _tone(3 * f, n + 2)) * _swell(20 + n, 0.4)
                for n, f in enumerate((220.0, 330.0, 440.0)))
    return (chord / chord.std() + 0.6 * air / air.std()) * _swell(8, 0.35)


# The deep one is made louder and the bright ones quieter, as the ear hears the middle of its range best.
SOUNDS = {"beacon_north": (glass, 0.8), "beacon_east": (roll, 0.9), "beacon_south": (throb, 1.5),
          "beacon_west": (reed, 0.8), "beacon_follow": (rush, 0.9)}



def line() -> np.ndarray:
    """Tracing the edge (P6-T51): the raster scan's land tone, 880 Hz, held steady so its pitch is plain, with a little
    of the notes above it, which make it easier to place."""
    return _tone(880.0) + 0.3 * _tone(1760.0, 1.0) + 0.12 * _tone(2640.0, 2.0)


STEADY = {"trace_edge": (line, 0.8)}


def make(event: str) -> np.ndarray:
    sound, weight = (SOUNDS | STEADY)[event]
    x = sound()
    return (x / np.sqrt((x ** 2).mean()) * LEVEL * weight).astype(np.float32)
