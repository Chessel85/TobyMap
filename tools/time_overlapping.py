"""Time Overlapping on a walk (P4-T17bd, DP231): the group made after each step, open, about England, Europe,
Somerset and the M5, at 2.5, 25 and 250 kilometres.

    .venv\\Scripts\\python.exe tools\\time_overlapping.py <pack>... [--steps 20] [--size 800x600]

For each feature, a walk starts at a place in it or on it, and goes one step a quarter of the scale, east, or north
for the M5. After each step the feature is made current again, as Enter on it or hierarchy mode does, and the
Overlapping group is made again, as it is after every move while it is open; the time of that, and how many items
it lists, are reported. The first, which reads the pack tiles, is not counted. The core only: no window, no sound.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

SCALES_M = (2500, 25000, 250000)
# Name, the layers it may be in, where the walk starts (lat, lon), and the direction of the steps.
FEATURES = [
    ("England", ("countries", "first_level", "regions", "home_nations"), (51.06, -1.31), "Right"),
    ("Europe", ("continents",), (51.06, -1.31), "Right"),
    ("Somerset", ("counties",), (51.015, -3.10), "Right"),
    ("M5", ("roads", "motorways", "major_roads"), (51.13, -2.985), "Up"),
]


def walk(s, steps: int) -> list[str]:
    """The walks, with a session already open, a line of words for each: made a function of its own, with its
    imports inside, so that tools/time_overlapping_web.py can run it in the browser's worker."""
    import statistics
    import time

    from mapcore import panel as panel_table
    from mapcore.describe import describer

    def nearest(values, target) -> int:
        return min(range(len(values)), key=lambda i: abs(values[i] - target))

    def listed(items) -> int:
        return sum(1 for i in panel_table.walk(items) if not panel_table.is_heading(i["id"]))

    out = [f"Window {s.map_size[0]} by {s.map_size[1]}."]
    for name, layers, (lat, lon), key in FEATURES:
        found = [r for r in s.search(name, limit=50) if r["name"] == name]
        hit = next((r for r in found if r["layer"] in layers), found[0] if found else None)
        if hit is None:
            out.append(f"{name}: not in these packs.")
            continue
        for scale in SCALES_M:
            s.world.lat, s.world.lon = lat, lon
            s.world.zoom_index = nearest(s.world.zoom_list, scale)
            s.world.step_index = nearest(s.world.step_list, scale / 4)
            s._panel_cache = None
            s.set_current_feature(hit["id"])
            heading = describer.words_facing(s.world, s.settings)
            s.panel_open = frozenset({"overlapping"})
            s._fill_group("overlapping", s.current_feature, heading)   # the first, which reads the pack tiles
            times, counts = [], []
            for _ in range(steps):
                s.press(key, "map")
                s.release()
                s.set_current_feature(hit["id"])
                current = s.current_feature
                t = time.perf_counter()
                g = s._fill_group("overlapping", current, heading)
                times.append((time.perf_counter() - t) * 1000)
                counts.append(listed(g["items"]))
            out.append(f"{name} ({hit['layer']}), scale {s.world.zoom_m / 1000:g} km, step {s.world.step_m / 1000:g} "
                       f"km: median {statistics.median(times):.0f} ms, slowest {max(times):.0f} ms, items listed "
                       f"{min(counts)} to {max(counts)}.")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+")
    ap.add_argument("--steps", type=int, default=20)
    ap.add_argument("--size", default="800x600", help="the map window in pixels, width x height")
    args = ap.parse_args(argv)
    from mapcore.session import MapSession

    width, height = (int(v) for v in args.size.split("x"))
    print(f"Packs: {', '.join(Path(p).name for p in args.packs)}.")
    s = MapSession(packs=[str(p) for p in args.packs])
    s.map_size = (width, height)
    for line in walk(s, args.steps):
        print(line, flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
