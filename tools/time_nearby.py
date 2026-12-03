"""Time Nearby on a walk (P4-T17az): the Information panel's Within, Nearby and Passed over made after each step, at
2.5, 25 and 250 kilometres, with the map window at two sizes.

    .venv\\Scripts\\python.exe tools\\time_nearby.py <pack>... [--steps 20] [--at 51.06,-1.31] [--count 30]

Each scale is walked east, one step a quarter of the scale, and after each step the panel's first three groups are
made again, as they are after every move; the time of that, and Nearby's count, are reported. Two window sizes:
800 by 600 pixels, where the scale distance is half the window's height, and 1600 by 900, wider. The core only:
no window, no sound.
"""
from __future__ import annotations

import argparse
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SCALES_M = (2500, 25000, 250000)
SIZES = ((800, 600), (1600, 900))


def nearest(values, target) -> int:
    return min(range(len(values)), key=lambda i: abs(values[i] - target))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+")
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--at", default="51.06,-1.31", help="where each walk starts, lat,lon (default: Winchester)")
    ap.add_argument("--count", type=int, default=30, help="Nearby's count (1 to 30)")
    args = ap.parse_args(argv)
    from mapcore.session import MapSession

    lat, lon = (float(v) for v in args.at.split(","))
    print(f"Packs: {', '.join(Path(p).name for p in args.packs)}. Start {lat}, {lon}. Nearby count {args.count}.")
    s = MapSession(packs=[str(p) for p in args.packs])
    s.settings.set("nearby_count", args.count)
    for width, height in SIZES:
        for scale in SCALES_M:
            s.map_size = (width, height)
            s.world.lat, s.world.lon = lat, lon
            s.world.zoom_index = nearest(s.world.zoom_list, scale)
            s.world.step_index = nearest(s.world.step_list, scale / 4)
            s._panel_cache = None
            s._panel_base()   # the first, which reads the pack tiles, not counted
            times, counts = [], []
            for _ in range(args.steps):
                s.press("Right", "map")
                s.release()
                s._panel_cache = None
                t = time.perf_counter()
                base = s._panel_base()
                times.append((time.perf_counter() - t) * 1000)
                counts.append(len(base["groups"]["nearby"]["items"]))
            print(f"Window {width} by {height}, scale {s.world.zoom_m / 1000:g} km, step {s.world.step_m / 1000:g} km: "
                  f"median {statistics.median(times):.0f} ms, slowest {max(times):.0f} ms, "
                  f"Nearby items {min(counts)} to {max(counts)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
