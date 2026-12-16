r"""Make three driving hums, for the PO to choose from (P5-T13x, P5-T6f, NAV-14).

    .venv\Scripts\python.exe tools\make_hum_samples.py [--out sounds\samples]

Writes hum-low-1-single-tone.wav, hum-low-2-octave.wav and hum-low-3-fifth.wav. All three are made
from the deep drone the PO liked best of P5-T6f's samples (checklist 11.9), with its wobble and its
road noise, but different intervals between its tones, as the PO did not like the deep drone's:

1. a single tone, with no interval;
2. the tone and the octave above it;
3. the tone and the fifth above it.

The driving hum plays an octave below its file (P5-T13w), so each file is made an octave above what
is heard: at 2 steps a second its lowest tone is heard at 75 Hz, as the deep drone's was. A tone
that low is faint on laptop speakers, which play almost nothing below about 150 Hz; headphones carry
it. Each loops without a join: it is LOOP_S long and every part of it repeats a whole number of times
in that length, so the end runs straight into the start. The players loop it for as long as the drive
lasts and play it faster, so higher, as the speed rises. The files are made, not recorded, so they are
under the same GPL-3.0 licence as the code. The folder is not in git.

To try one, choose it as the Driving hum's own sound file in Settings, Earcons. The soft whine of
P5-T6f is still the default drive-hum.wav that tools/make_placeholder_sounds.py makes, until the PO
chooses.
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
    """The default drive-hum.wav, sample 1 of P5-T6f: a soft tone at 110 Hz with its overtones and a faint whine above."""
    body = tone(110) + tone(220, 0.6) + tone(330, 0.3) + tone(440, 0.15)
    whine = tone(880, 0.12) + tone(1320, 0.05)
    return normalised((body + whine) * wobble(5, 0.15))


# The deep drone's lowest tone as heard while driving at 2 steps a second, and so in the file an octave up, as the
# hum plays an octave below its file (P5-T13w).
LOW_HEARD_HZ = 75
LOW_FILE_HZ = 2 * LOW_HEARD_HZ


def low(*upper: tuple[float, float]) -> np.ndarray:
    """The deep drone's lowest tone, with upper tones at (ratio, level), its wobble and its road noise, all made an
    octave up in the file, so heard where the deep drone's were."""
    body = tone(LOW_FILE_HZ) + sum((tone(LOW_FILE_HZ * ratio, level) for ratio, level in upper), np.zeros(N))
    return normalised(body * wobble(2.5, 0.1) + 0.25 * band_noise(200, 1200, 3))


def samples() -> dict[str, np.ndarray]:
    """The three low hums of P5-T13x: a single tone, an octave, and a fifth."""
    return {
        "hum-low-1-single-tone.wav": low(),
        "hum-low-2-octave.wav": low((2.0, 0.6)),
        "hum-low-3-fifth.wav": low((1.5, 0.6)),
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
