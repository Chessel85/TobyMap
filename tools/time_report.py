"""Time the report of a long list (P4-T17ba, DP227): the Baltic Sea's islands built, sorted each way and filtered
by one letter, each to be under 1 second.

    .venv\\Scripts\\python.exe tools\\time_report.py <pack>... [--feature "Baltic Sea"] [--letter a] [--made-up 29972]

With a pack, the feature's shores are read from it, as Run report under its Shores heading does, cold: no record
read before. The report opens with no name read; the first rows read their own; every name is then read, as in the
background, and timed apart, as it is not held to 1 second; then name order and the filter (P4-T17ba1). With --made-up N and no pack, N made-up items with made-up names, to time the sorting and filtering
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
    background: list[float] = []
    if args.packs:
        from mapcore.session import MapSession
        from mapcore.report import NO_BOX
        import numpy as np

        session = MapSession(packs=args.packs)
        found = session.store.search(args.feature, limit=1)
        if not found:
            print(f"{args.feature} was not found.")
            return 1
        ids = [i for i, _km in session.store.relationships(found[0].id).get("shores", ())]
        print(f"{found[0].name}: {len(ids):,} features on its shores.")

        def build():   # as ReportDialog.open: boxes from the feature table, no name read (P4-T17ba1)
            boxes = session.store.boxes_of(ids)
            kept = ~np.all(boxes == np.array(NO_BOX), axis=1)
            lats, lons = box_centres(boxes[kept])
            return Report([ids[k] for k in np.flatnonzero(kept).tolist()], lats, lons, found[0].lat, found[0].lon)

        def names_of_rows(report):   # the rows in view read their own names
            places = [report.shown_at(r) for r in range(25)]
            places = [k for k in places if k is not None]
            report.give_names(places, session.store.names_of([report.ids[k] for k in places]))

        def read_names(report):   # in the background: not held to the 1 second
            return session.store.names_of(report.ids)
    else:
        n = args.made_up or 29_972
        rng = random.Random(1)
        made = ["".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(4, 14))).title() for _ in range(n)]
        lats = [rng.uniform(53.5, 66.0) for _ in range(n)]
        lons = [rng.uniform(9.0, 30.0) for _ in range(n)]
        print(f"{n:,} made-up items.")

        def build():
            return Report([f"item:{k}" for k in range(n)], lats, lons, 59.0, 20.0)

        def names_of_rows(report):
            places = [report.shown_at(r) for r in range(25)]
            report.give_names(places, [made[k] for k in places])

        def read_names(report):
            return list(made)
    report = _timed("Opened, nearest first, no name read", build, times)
    _timed("The first 25 rows' names", lambda: names_of_rows(report), times)
    _timed("Sorted, bearing", lambda: report.choose(sort="bearing"), times)
    _timed("Sorted, distance", lambda: report.choose(sort="distance"), times)
    names = _timed("Every name read, in the background (not held to 1 second)", lambda: read_names(report), background)
    _timed("Names given", lambda: report.give_all_names(names), times)
    _timed("Sorted, name", lambda: report.choose(sort="name"), times)
    _timed(f"Filtered by {args.letter}", lambda: report.choose(text=args.letter), times)
    print(f"{report.shown:,} of {report.count:,} items shown after the filter.")
    worst = max(times)
    print(f"Slowest, apart from the names read in the background: {worst * 1000:,.0f} milliseconds. "
          + ("Every one under 1 second." if worst < 1.0 else "Over 1 second: not fast enough."))
    return 0 if worst < 1.0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
