"""Time Passed over (P4-T17bf, DP233, DP234): the search along a held key's path, on the desktop's core.

    .venv\\Scripts\\python.exe tools\\time_passed.py <pack>... [--at 51.063,-1.316] [--steps 20]

The walks:

* A 30 km hold from Winchester towards Salisbury, west, at Scale 2.5 kilometres with 250 metre steps: 120 held steps,
  then the release.
* 20 held steps west at Scale 25, 250 and 1,000 kilometres, each step a quarter of the scale.

For each: the held steps' time, the search after the release, how many items, and the panel made with Passed over
open. With the search in parts (P4-T17bf), also the longest single part with no time limit: on the web a key
pressed during the search waits for at most one part, so this is what a key waits for, plus the part's own budget.
Then the 30 km hold again with the group closed and its earcon off: the release, and the time to open the group
(its search and the panel). The core only: no window, no sound.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

WALKS = (("30 km hold", 2500, 250, 120), ("20 held steps", 25000, None, None),
         ("20 held steps", 250000, None, None), ("20 held steps", 1000000, None, None))


def nearest(values, target) -> int:
    return min(range(len(values)), key=lambda i: abs(values[i] - target))


def ms(seconds: float) -> str:
    return f"{seconds * 1000:,.0f} ms"


def hold(s, steps: int) -> float:
    """Hold Left for this many steps and let go; the time of the steps and the release."""
    t = time.perf_counter()
    s.run("move.west", held=True)
    for _ in range(steps - 1):
        s.run("move.west", held=True, repeat=True)
    s.release()
    return time.perf_counter() - t


def place(s, lat, lon, zoom_m, step_m) -> None:
    s.world.lat, s.world.lon = lat, lon
    s.world.zoom_index = nearest(s.world.zoom_list, zoom_m)
    s.world.step_index = nearest(s.world.step_list, step_m)
    s._crossed_clear()


def longest_part(s, job) -> tuple[float, int]:
    """The longest single step of the search in parts, and how many steps; (0, 0) before P4-T17bf."""
    if not hasattr(s, "_crossed_steps"):
        return 0.0, 0
    steps = s._crossed_steps(job)
    worst, count = 0.0, 0
    while True:
        t = time.perf_counter()
        try:
            next(steps)
        except StopIteration:
            return max(worst, time.perf_counter() - t), count
        worst = max(worst, time.perf_counter() - t)
        count += 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+")
    ap.add_argument("--at", default="51.063,-1.316", help="where each walk starts, lat,lon (default: Winchester)")
    ap.add_argument("--steps", type=int, default=20)
    args = ap.parse_args(argv)
    from mapcore.session import MapSession

    lat, lon = (float(v) for v in args.at.split(","))
    print(f"Packs: {', '.join(Path(p).name for p in args.packs)}. Start {lat}, {lon}, walking west.")
    s = MapSession(packs=[str(p) for p in args.packs])
    s.start()
    s.panel(open=["crossed"])
    for name, zoom_m, step_m, steps in WALKS:
        steps = steps or args.steps
        step_m = step_m or zoom_m / 4
        for attempt in ("cold", "warm"):
            place(s, lat, lon, zoom_m, step_m)
            held = hold(s, steps)
            job = s.crossed_job()
            t = time.perf_counter()
            found = s.crossed_search(job)
            search = time.perf_counter() - t
            s.crossed_finish(job, found)
            t = time.perf_counter()
            s.panel(open=["crossed"])
            panel = time.perf_counter() - t
            part, parts = longest_part(s, job)
            print(f"{name} at Scale {s.world.zoom_m / 1000:g} km, step {s.world.step_m / 1000:g} km, {attempt}: "
                  f"{steps} steps {ms(held)}, search {ms(search)}, {len(found or []):,} items, panel {ms(panel)}"
                  + (f", longest part {ms(part)} of {parts:,}" if parts else ""))
    if hasattr(s, "crossed_waiting"):
        name, zoom_m, step_m, steps = WALKS[0]
        s.settings.set("earcon_on_crossed_added", False)
        for attempt in ("cold", "warm"):
            s.panel(open=[])
            s.panel_at_group = None
            place(s, lat, lon, zoom_m, step_m)
            held = hold(s, steps)
            assert s.crossed_waiting()
            t = time.perf_counter()
            s.panel(open=["crossed"])
            job = s.crossed_job()
            s.crossed_finish(job, s.crossed_search(job))
            groups = s.panel(open=["crossed"])
            opened = time.perf_counter() - t
            count = next(g for g in groups if g["id"] == "crossed")["label"]
            print(f"{name}, group closed and its earcon off, {attempt}: {steps} steps {ms(held)} with no search; "
                  f"opening the group, its search and panel {ms(opened)}: {count}")
    s.store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
