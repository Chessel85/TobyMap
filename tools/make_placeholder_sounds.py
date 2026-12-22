r"""Make a short, distinct placeholder tone for every earcon (P1-T12, SON-6, SON-8).

    .venv\Scripts\python.exe tools\make_placeholder_sounds.py [--out sounds]

Writes one WAV file for each earcon in mapcore/describe/earcons.yaml. A file
that already exists is left alone, so your own sounds are never overwritten
(DP111). Only the standard library is used, except for the beacon: the soft whump
the PO chose from tools/make_beacon_samples.py (P2-T16h), made with NumPy; and the driving
hum, a loop, sample 1 of tools/make_hum_samples.py (P5-T6f).
"""
from __future__ import annotations

import argparse
import math
import struct
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from mapcore.describe import earcon_list  # noqa: E402

RATE = 44100
# event: list of (frequency in Hz, seconds); the tick is soft and the blocked sound is low and flat.
TONES = {
    "tick": [(1800, 0.025)],
    "blocked": [(180, 0.12), (140, 0.16)],
    "crossed_added": [(880, 0.06), (1320, 0.08)],
    "ding": [(1568, 0.25)],
    "no_data": [(330, 0.1), (330, 0.1)],
    "ambiguous_up": [(660, 0.08), (990, 0.08), (660, 0.08)],
    "line_crossing": [(1200, 0.04), (900, 0.04)],
    "beyond_view": [(500, 0.15)],
    "item_direction": [(520, 0.07), (780, 0.1)],
    "network_link": [(990, 0.06)],   # P5-T2j: short, so the words follow quickly
    "meridian_crossed": [(700, 0.05), (1050, 0.05)],    # stand-ins only: the product owner's own files are kept in git
    "equator_crossed": [(1050, 0.05), (700, 0.05)],
    "layer_continent": [(196, 0.12), (262, 0.18)],
    "layer_country": [(392, 0.08), (494, 0.12)],
    "layer_region": [(587, 0.06), (587, 0.06)],
    "layer_water": [(300, 0.07), (360, 0.07), (300, 0.07), (360, 0.07)],
    "layer_river": [(420, 0.05), (380, 0.05), (340, 0.05), (300, 0.05)],
    "layer_road": [(250, 0.05), (250, 0.05), (250, 0.05)],
    "layer_railway": [(700, 0.04), (560, 0.04), (700, 0.04), (560, 0.04)],
    "layer_town": [(660, 0.05), (880, 0.05), (1100, 0.07)],
    "layer_mountain": [(150, 0.14), (120, 0.18)],
    "layer_peak": [(200, 0.06), (400, 0.06), (800, 0.1)],
    "layer_path": [(500, 0.04), (450, 0.04), (500, 0.04), (450, 0.04), (500, 0.04)],   # P4-T1i, stand-ins
    "layer_park": [(440, 0.1), (554, 0.1), (659, 0.14)],
    "layer_poi": [(1040, 0.05), (1040, 0.05)],
    "beacon": [],   # made by make_beacon_samples.soft_whump instead (P2-T16h)
    "beacon_north": [], "beacon_east": [], "beacon_south": [], "beacon_west": [], "beacon_follow": [], "trace_edge": [],   # make_shape_beacons.py (P6-T38)
    "drive_hum": [],   # made by make_hum_samples.soft_whine instead, a loop (P5-T6f)
    # P6-T27: shape mode's scan. Each sample of a row is 50 ms, so the tones last as long and run into each other.
    "scan_land": [(880, 0.05)],
    "scan_outside": [(220, 0.05)],
    "scan_edge": [(2400, 0.008)],
    "shape_working": [(1400, 0.012), (0, 0.03), (1400, 0.012)],   # P6-T36: a soft double click each second
    "shape_finished": [(523, 0.07), (659, 0.07), (784, 0.07), (1047, 0.26)],   # P6-T37: a small fanfare, a rising chord
}
VOLUME = 0.35
# Earcons quieter than VOLUME: the fanfare at three quarters of it, the PO's choice (P6-T52).
SOFTER: dict[str, float] = {"scan_outside": 0.2, "shape_finished": 0.75 * VOLUME}


def samples(tones, volume: float = VOLUME) -> list[int]:
    out: list[int] = []
    for freq, seconds in tones:
        n = int(RATE * seconds)
        for i in range(n):
            fade = min(1.0, i / (RATE * 0.004), (n - i) / (RATE * 0.008))   # no clicks at the ends
            out.append(int(32767 * volume * fade * math.sin(2 * math.pi * freq * i / RATE)))
    return out


def write(path: Path, tones, volume: float = VOLUME) -> None:
    data = samples(tones, volume)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{len(data)}h", *data))


def write_beacon(path: Path) -> None:
    """The beacon: the soft whump, a low tone falling in pitch as it dies away (P2-T16h, SON-10)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import make_beacon_samples

    make_beacon_samples.write(path, make_beacon_samples.soft_whump())


def write_hum(path: Path) -> None:
    """The driving hum: a quiet loop like an electric car, sample 1 of tools/make_hum_samples.py (P5-T6f, NAV-14)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import make_hum_samples

    make_hum_samples.write(path, make_hum_samples.soft_whine())


def write_shape_beacon(path: Path, event: str) -> None:
    """A beacon of shape mode's drive, each a sound of its own (tools/make_shape_beacons.py, P6-T38)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import make_beacon_samples
    import make_shape_beacons

    make_beacon_samples.write(path, make_shape_beacons.make(event))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "sounds"))
    out = Path(parser.parse_args(argv).out)
    out.mkdir(parents=True, exist_ok=True)
    for e in earcon_list():
        target = out / e["file"]
        if target.exists():
            print(f"Kept {target.name}, which is already there.")
            continue
        if e["event"] == "beacon":
            write_beacon(target)
        elif e["event"].startswith("beacon_") or e["event"] == "trace_edge":
            write_shape_beacon(target, e["event"])
        elif e["event"] == "drive_hum":
            write_hum(target)
        else:
            write(target, TONES[e["event"]], SOFTER.get(e["event"], VOLUME))
        print(f"Wrote {target.name}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
