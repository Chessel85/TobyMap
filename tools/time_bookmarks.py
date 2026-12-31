"""Time long bookmark lists on the desktop (P4-T17ba5, DP236): made-up lists of 50,000 bookmarks, in three layouts,
while stepping with the Bookmarks group open.

    .venv\\Scripts\\python.exe tools\\time_bookmarks.py <pack>... [--count 50000] [--steps 20] [--write-files FOLDER]

The layouts: spread over the whole world; in one small area, 2 kilometres across, round Winchester, where the walk
starts; and in clusters, 50 of 1,000 bookmarks each across the world, one of them at Winchester. For each, timed:
opening the file in the bookmark manager, with OK; each tap of Right, the press and its release (what is said), the Bookmarks
group made again, in each order, and the map drawn at 1200 by 800 pixels; then the Run report opened and put in
name order. The same walk with no bookmarks is timed first, to compare.

--write-files writes each layout as a GeoJSON file, for tools/time_bookmarks_web.py.
"""
from __future__ import annotations

import argparse
import math
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

START = {"lat": 51.06, "lon": -1.31, "zoom_m": 10000, "step_m": 250}
SIZE = (1200, 800)
LAYOUTS = ("spread", "small", "clusters")


def made_up(layout: str, count: int, seed: int = 236) -> list[tuple[str, float, float]]:
    """(name, lat, lon) of count made-up bookmarks in a layout."""
    rnd = random.Random(seed)

    def near(lat, lon, metres):
        r = metres * math.sqrt(rnd.random())
        a = rnd.random() * 2 * math.pi
        return (lat + r * math.cos(a) / 111_320.0,
                lon + r * math.sin(a) / (111_320.0 * max(0.01, math.cos(math.radians(lat)))))

    def anywhere():
        return math.degrees(math.asin(rnd.uniform(-1, 1))), rnd.uniform(-180, 180)

    centres = [(START["lat"], START["lon"])] + [anywhere() for _ in range(49)]
    out = []
    for k in range(count):
        if layout == "spread":
            lat, lon = anywhere()
        elif layout == "small":
            lat, lon = near(START["lat"], START["lon"], 1000)
        else:
            lat, lon = near(*centres[k * 50 // count], 500)
        out.append((f"Point {k + 1:05d} {rnd.choice(['Oak', 'Mill', 'Cross', 'Well', 'Barrow', 'Stone'])}", lat, lon))
    return out


def file_text(layout: str, count: int) -> str:
    from mapcore import bookmark_files
    from mapcore import bookmarks as bm

    b = bm.Bookmarks(lists=[bm.BookmarkList(f"Made up {layout}")])
    for name, lat, lon in made_up(layout, count):
        b.add(0, name, lat, lon)
    return bookmark_files.geojson_text(b, 0)


def ms(f) -> tuple[float, object]:
    t = time.perf_counter()
    got = f()
    return (time.perf_counter() - t) * 1000, got


def summary(values: list[float]) -> str:
    if not values:
        return "none"
    return f"median {statistics.median(values):,.0f} ms, slowest {max(values):,.0f} ms"


def walk(s, steps: int) -> dict[str, list[float]]:
    from mapcore.render import scene as scene_mod

    s.world.lat, s.world.lon = START["lat"], START["lon"]
    times: dict[str, list[float]] = {"press": [], "draw": []}
    for how in ("natural", "distance", "bearing", "name"):
        times[f"group, {how}"] = []
    for _ in range(steps):
        t, _r = ms(lambda: (s.press("Right", "map"), s.release()))   # a tap: the names are drawn after it
        times["press"].append(t)
        for how in ("natural", "distance", "bearing", "name"):
            s.panel_sorts = {f"bookmarks/heading:bookmarks:{li}": how for li in range(len(s.bookmarks.lists))}
            t, _g = ms(lambda: s.panel(open={"bookmarks"}))
            times[f"group, {how}"].append(t)
        t, frame = ms(lambda: s.scene(*SIZE))
        times["draw"].append(t)
    times["marks drawn"] = [float(len(frame["bookmarks"]))]
    times["names drawn"] = [float(sum(1 for m in frame["bookmarks"] if m["text"]))]
    return times


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("packs", nargs="*", type=Path)
    parser.add_argument("--count", type=int, default=50_000)
    parser.add_argument("--steps", type=int, default=20)
    parser.add_argument("--write-files", type=Path)
    args = parser.parse_args(argv)
    if args.write_files:
        args.write_files.mkdir(parents=True, exist_ok=True)
        for layout in LAYOUTS:
            (args.write_files / f"{layout}.geojson").write_text(file_text(layout, args.count), encoding="utf-8")
        print(f"Wrote {len(LAYOUTS)} files to {args.write_files}")
        if not args.packs:
            return 0
    from mapcore.session import MapSession

    s = MapSession(packs=[str(p) for p in args.packs], saved_state=dict(START))
    s.start()
    s.scene(*SIZE)
    lines = [f"Long bookmark lists, desktop, {args.count:,} bookmarks, {args.steps} steps Right of "
             f"{START['step_m']} metres from Winchester at a scale of {START['zoom_m'] // 1000} km, a map of "
             f"{SIZE[0]} by {SIZE[1]} pixels.", ""]

    def report(title: str, times: dict) -> None:
        lines.append(f"## {title}")
        lines.append("")
        for key, values in times.items():
            if key in ("marks drawn", "names drawn"):
                lines.append(f"* {key.capitalize()} at the end: {int(values[0]):,}")
            else:
                lines.append(f"* {key.capitalize()}: {summary(values)}")
        lines.append("")
        print("\n".join(lines[-len(times) - 3:]), flush=True)

    report("No bookmarks", walk(s, args.steps))
    for layout in LAYOUTS:
        text = file_text(layout, args.count)
        before = len(s.bookmarks.lists)
        opened, r = ms(lambda: s.run("bookmark.manager_file_opened", text=text, file=f"{layout}.geojson"))
        ok, _r = ms(lambda: s.bookmarks_changed(s.start()))
        li = len(s.bookmarks.lists) - 1
        times = walk(s, args.steps)
        times = {"file opened": [opened], "kept (the bookmarks file written)": [ok], **times}
        line = next(c for g in s.panel(open={"bookmarks"}) if g["id"] == "bookmarks"
                    for h in g["items"] if h["id"] == f"heading:bookmarks:{li}" for c in h["children"][-1:])
        t, _r = ms(lambda: s.run("panel.go", item=line["id"]))
        times["report opened"] = [t]
        t, _r = ms(lambda: (s.run("report.sort", sort="name"), s.report_rows(0, 25)))
        times["report by name, first rows"] = [t]
        t, _r = ms(lambda: (s.run("report.filter", text="oak"), s.report_rows(0, 25)))
        times["report filtered"] = [t]
        s.run("report.close")
        report(f"{layout.capitalize()}: {r.announcements[0]['text'] if r.announcements else ''}", times)
        # This list off again, so each layout is timed alone.
        s.bookmarks.lists[li].on = False
        s.bookmarks_changed(s.start())
        assert len(s.bookmarks.lists) == before + 1
    s.store.close()
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
