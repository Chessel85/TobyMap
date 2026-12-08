"""Time the network in the store (P5-T2a; NFR-1): a walk of junction to junction moves on real packs.

Each move, as network mode will make it: from a junction, choose a link other than the way you came (at random,
the same each run), find the next stop point or junction along it, read that junction with its links, and ask
whether travel carries on in another pack. Also the nearest point on a road to the walk's points, as entering
network mode asks. The time of each is said: the median, the 95th percentile and the slowest, for the first moves
into new pack tiles and for all.

A move must leave most of the 150 milliseconds for speech. P5-T2t extends this to the whole of a move through the
session, on the desktop and in both browsers.

    .venv\\Scripts\\python.exe tools\\time_network.py <pack>... [--moves 200] [--at lat,lon] [--type roads]
"""
from __future__ import annotations

import argparse
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mapcore.packs.pack import Pack  # noqa: E402
from mapcore.store.store import Store  # noqa: E402

AT = (50.9285, -1.3770)   # Spring Road and Chessel Avenue, Southampton (a P5-T1k check place)
STOPS = ("bus stop", "pedestrian crossing", "level crossing", "station", "bridge", "tunnel", "culvert")


def _said(name: str, times: list[float]) -> str:
    if not times:
        return f"{name}: none."
    ms = sorted(t * 1000 for t in times)
    p95 = ms[min(len(ms) - 1, int(round(0.95 * (len(ms) - 1))))]
    return (f"{name}: {len(ms)} times. Median {statistics.median(ms):.2f} ms, "
            f"95th percentile {p95:.2f} ms, slowest {ms[-1]:.2f} ms.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("packs", nargs="+")
    ap.add_argument("--moves", type=int, default=200)
    ap.add_argument("--at", default=f"{AT[0]},{AT[1]}")
    ap.add_argument("--type", default="roads")
    args = ap.parse_args(argv)
    lat, lon = (float(v) for v in args.at.split(","))

    t0 = time.perf_counter()
    store = Store([Pack(p) for p in args.packs])
    print(f"Packs opened in {(time.perf_counter() - t0) * 1000:.0f} ms.")
    nets = store.network
    rng = random.Random(5)

    t0 = time.perf_counter()
    on = nets.nearest(lat, lon, args.type, within_m=200)
    first = time.perf_counter() - t0
    if on is None:
        print("No link within 200 metres of the starting point.")
        return 1
    print(f"Nearest link to the start: {on.link.name or on.link.kind}, {on.away_m:.0f} metres away, "
          f"in {first * 1000:.1f} ms, reading its first records.")
    junction = nets.junction(nets.next_along(on.link, on.along_m, True).junction)
    came = on.link
    moves, new_tiles, nearest_times, joins = [], [], [], 0
    seen: set = set()
    names: list[str] = []
    for _ in range(args.moves):
        t0 = time.perf_counter()
        ends = [e for e in junction.ends if e.link.id.number != came.id.number] or list(junction.ends)
        end = rng.choice(ends)
        nxt = nets.next_along(end.link, 0.0 if end.at_start else end.link.length_m, end.at_start, stops=STOPS)
        if nxt.junction is not None:
            arrived = nets.junction(nxt.junction)
            joined = nets.join(arrived, end.link) if arrived is not None else None
            if joined is not None and joined.junction is not None:
                arrived = joined.junction
                joins += 1
        else:
            # A stop point: carry on to the junction beyond it, as Up again would.
            arrived = nets.junction(nets.next_along(end.link, nxt.along_m, end.at_start).junction)
        took = time.perf_counter() - t0
        tile = (arrived.id.pack, arrived.id.x, arrived.id.y) if arrived is not None else None
        (new_tiles if tile not in seen else moves).append(took)
        seen.add(tile)
        if arrived is None:
            print("A junction could not be read; the walk stops.")
            break
        names.append(end.link.name or end.link.kind)
        t0 = time.perf_counter()
        nets.nearest(arrived.lat + 0.0002, arrived.lon, args.type)
        nearest_times.append(time.perf_counter() - t0)
        junction, came = arrived, end.link
    print(f"Walked {len(names)} moves over {len(seen)} pack tiles, joining another pack {joins} times; "
          f"the last roads: {', '.join(names[-5:])}.")
    print(_said("Moves into a pack tile not read before", new_tiles))
    print(_said("Moves within pack tiles already read", moves))
    print(_said("All moves", new_tiles + moves))
    print(_said("Nearest point on a link, 20 metres from each junction", nearest_times))
    if store.problems:
        print("Problems: " + "; ".join(store.problems))
    store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
