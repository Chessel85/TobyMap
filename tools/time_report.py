"""Time the report of a long list (P4-T17ba, DP227): the Baltic Sea's islands built, sorted each way and filtered
by one letter, each to be under 1 second.

    .venv\\Scripts\\python.exe tools\\time_report.py <pack>... [--feature "Baltic Sea"] [--letter a] [--made-up 29972]

With a pack, the feature's shores are read from it, as Run report under its Shores heading does, cold: no record
read before. With --made-up N and no pack, N made-up items with made-up names, to time the sorting and filtering
alone. The browsers' times are taken with the same code in Pyodide by the browser tests.
"""
from __future__ import annotations

import argparse
import random
import string
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _timed(label: str, work, times: list) -> object:
    started = time.perf_counter()
    got = work()
    took = time.perf_counter() - started
    times.append(took)
    print(f"{label}: {took * 1000:,.0f} milliseconds", flush=True)
    return got


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="*", help="pack files")
    ap.add_argument("--feature", default="Baltic Sea", help="the feature whose shores are listed")
    ap.add_argument("--letter", default="a", help="the letter the filter is given")
    ap.add_argument("--made-up", type=int, default=0, help="time this many made-up items, with no pack")
    args = ap.parse_args(argv)
    from mapcore.report import Report, box_centres

    times: list[float] = []
    if args.packs:
        from mapcore.session import MapSession

        session = MapSession(packs=args.packs)
        found = session.store.search(args.feature, limit=1)
        if not found:
            print(f"{args.feature} was not found.")
            return 1
        ids = [i for i, _km in session.store.relationships(found[0].id).get("shores", ())]
        print(f"{found[0].name}: {len(ids):,} features on its shores.")

        def build():
            names, boxes = session.store.names_and_boxes(ids)
            kept = [k for k, n in enumerate(names) if n is not None]
            lats, lons = box_centres(boxes[kept])
            return Report([ids[k] for k in kept], [names[k] for k in kept], lats, lons, found[0].lat, found[0].lon)
    else:
        n = args.made_up or 29_972
        rng = random.Random(1)
        names = ["".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(4, 14))).title() for _ in range(n)]
        lats = [rng.uniform(53.5, 66.0) for _ in range(n)]
        lons = [rng.uniform(9.0, 30.0) for _ in range(n)]
        print(f"{n:,} made-up items.")

        def build():
            return Report([f"item:{k}" for k in range(n)], names, lats, lons, 59.0, 20.0)
    report = _timed("Built, nearest first", build, times)
    for how in ("bearing", "name", "distance"):
        _timed(f"Sorted, {how}", lambda how=how: report.choose(sort=how), times)
    _timed(f"Filtered by {args.letter}", lambda: report.choose(text=args.letter), times)
    print(f"{report.shown:,} of {report.count:,} items shown after the filter.")
    worst = max(times)
    print(f"Slowest: {worst * 1000:,.0f} milliseconds. " + ("Every one under 1 second." if worst < 1.0
                                                            else "Over 1 second: not fast enough."))
    return 0 if worst < 1.0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
