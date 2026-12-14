r"""Make three placeholder driving hums, for the PO to choose from (P5-T6f, NAV-14).

    .venv\Scripts\python.exe tools\make_hum_samples.py [--out sounds\samples]

Writes hum-1-soft-whine.wav, hum-2-deep-drone.wav and hum-3-motor-whir.wav. Each is a low,
quiet hum, like an electric car, that loops without a join: it is LOOP_S long and every part of
it repeats a whole number of times in that length, so the end runs straight into the start. The
players loop it for as long as the drive lasts and play it faster, so higher, as the speed rises.
Some of each is an octave or two up, so it is still heard on laptop speakers, which play almost
nothing below about 150 Hz. The files are made, not recorded, so they are under the same GPL-3.0
licence as the code. The folder is not in git.

To try one, choose it as the Driving hum's own sound file in Settings, Earcons. Sample 1, the soft
whine, is the default drive-hum.wav that tools/make_placeholder_sounds.py makes, until the PO chooses.
"""
from __future__ import annotations

import argparse
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RATE = 44100
LOOP_S = 0.4                    # every frequency is a whole number of times 1 / LOOP_S, 2.5 Hz, so it loops cleanly
N = int(RATE * LOOP_S)
PEAK = 0.25                     # quiet: under the speech and the other sounds
T = np.arange(N) / RATE


def tone(hz: float, level: float = 1.0) -> np.ndarray:
    hz = round(hz * LOOP_S) / LOOP_S   # a whole number of cycles in the loop
    return level * np.sin(2 * np.pi * hz * T)


def wobble(hz: float, depth: float) -> np.ndarray:
    """A slow rise and fall in loudness, so the hum sounds alive; hz a whole number of times 2.5."""
    return 1.0 - depth * (0.5 + 0.5 * np.cos(2 * np.pi * hz * T))


def band_noise(low_hz: float, high_hz: float, seed: int) -> np.ndarray:
    """Noise between low_hz and high_hz that loops: made from the loop's own frequencies only."""
    rng = np.random.default_rng(seed)
    freqs = np.fft.rfftfreq(N, 1 / RATE)
    spectrum = (rng.standard_normal(len(freqs)) + 1j * rng.standard_normal(len(freqs)))
    spectrum[(freqs < low_hz) | (freqs > high_hz)] = 0
    noise = np.fft.irfft(spectrum, N)
    return noise / np.abs(noise).max()


def normalised(x: np.ndarray) -> np.ndarray:
    return (x / np.abs(x).max() * PEAK).astype(np.float32)


def soft_whine() -> np.ndarray:
    """Sample 1, the default drive-hum.wav: a soft tone at 110 Hz with its overtones and a faint whine above."""
    body = tone(110) + tone(220, 0.6) + tone(330, 0.3) + tone(440, 0.15)
    whine = tone(880, 0.12) + tone(1320, 0.05)
    return normalised((body + whine) * wobble(5, 0.15))


def deep_drone() -> np.ndarray:
    """Sample 2: lower and fuller, with a little road noise under it."""
    body = tone(75) + tone(150, 0.8) + tone(225, 0.5) + tone(300, 0.3) + tone(450, 0.15)
    return normalised(body * wobble(2.5, 0.1) + 0.25 * band_noise(100, 600, 3))


def motor_whir() -> np.ndarray:
    """Sample 3: a brighter whir, the odd overtones of 130 Hz, with soft tyre noise."""
    body = sum(tone(130 * k, 1 / k) for k in (1, 3, 5, 7))
    return normalised(body * wobble(7.5, 0.2) + 0.15 * band_noise(300, 2000, 5))


def samples() -> dict[str, np.ndarray]:
    return {
        "hum-1-soft-whine.wav": soft_whine(),
        "hum-2-deep-drone.wav": deep_drone(),
        "hum-3-motor-whir.wav": motor_whir(),
    }


def write(path: Path, mono: np.ndarray) -> None:
    data = (np.clip(mono, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(data.tobytes())


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "sounds" / "samples"))
    out = Path(parser.parse_args(argv).out)
    out.mkdir(parents=True, exist_ok=True)
    for name, mono in samples().items():
        write(out / name, mono)
        print(f"Wrote {name}, a loop of {len(mono) / RATE:.2f} seconds.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
