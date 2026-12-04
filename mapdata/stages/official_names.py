"""Stage "official-names": an area that shares its name with an island in it is said by its official name (P4-T17aa).

The Bailiwick of Guernsey takes in Alderney, Sark and Herm as well as the island of Guernsey, and OpenStreetMap
names both "Guernsey", so Within said "Guernsey" twice (checklist 14.2). The rule, for any pack:

* An area of the layers setting (countries, regions and counties) is looked at when an island of the islands layer
  has the same name, made plain as search makes it, is inside the area (the relationships stage's "in"), and is
  not the same land as the area (not in its "same", DP71). The island of Guernsey is inside the Bailiwick, but is
  only about five sixths of its land.
* The island must also be at least min_share of the area's land (0.5), so the two are easily confused. The world's
  data has a small island named Australia in Australia and one named Paraguay in Paraguay: neither renames its
  country, which would then be "Commonwealth of Australia" everywhere in it.
* Such an area takes OpenStreetMap's English official name (official_name:en), or its official name
  (official_name) when the area's English name is its own name, so the official name is in English too. The
  official name must hold the area's name as whole words, and differ from it: "Bailiwick of Guernsey". The local
  name becomes the official name, where OpenStreetMap's official name holds the local name.
* An area that is the same land as its island, such as Jersey, the country, and Jersey, the island, keeps its
  name: the two are one place, said once with both kinds (P4-T17ab). So are the Isle of Wight and Sark.

The official names are read from the planet file in a short-lived process, only for the areas the rule finds:
each is looked for among the areas with an official name in its own box, as looking an object up by its number
alone reads the whole planet file each time (on the world's 120 areas it ran for 15 minutes, using 25 GB, and was
stopped). An area with no official name, or one that does not hold its name, keeps its
name, and the log says so.

The stage is placed just before the corrections stage, so a correction rule can still rename any area, and a change
here runs only the corrections, the writing and the checks again. It writes the features record again, with the
names changed; the shapes and the relationships are passed on unchanged.

Settings: source (planet), layers ([countries, regions, counties]), islands_layer (islands) and min_share (0.5).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

from mapcore.search import normalise
from mapdata.pipeline import features
from mapdata.pipeline.errors import BuildStopped
from mapdata.stages.geodesy import area_km2
from mapdata.stages.relationships import FILE as REL_FILE

READ_VERSION = "official-names-2"
REQUEST = "request.json"
READ_FILE = "official names read.json"
TAGS = ("name", "name:en", "official_name", "official_name:en")
DEFAULTS = {"layers": ["countries", "regions", "counties"], "islands_layer": "islands", "min_share": 0.5}
OSM_ID = re.compile(r"^osm:([nwr])(\d+)")


# Which areas share their name with an island -------------------------------------------------------------------

def candidates(records: list[dict], rel: dict[int, dict], layers, islands_layer: str) -> list[tuple[int, int]]:
    """(area, island) for each area of the layers with an island of its name inside it that is not the same land,
    by the records' numbers, in the areas' order."""
    layers = set(layers)
    out = []
    for i, r in enumerate(records):
        if r.get("layer") != islands_layer or not r.get("name"):
            continue
        key = normalise(r["name"])
        for a in (rel.get(i) or {}).get("in") or ():
            area = records[a]
            if area.get("layer") not in layers or normalise(area.get("name") or "") != key:
                continue
            if i in ((rel.get(a) or {}).get("same") or ()) or a in ((rel.get(i) or {}).get("same") or ()):
                continue   # one place, said once (P4-T17ab)
            out.append((a, i))
    return sorted(out)


def large_enough(found: list[tuple[int, int]], km2: dict[int, float], min_share: float) -> list[tuple[int, int]]:
    """Of the pairs found, each area once, with its largest island of its name, when that island is at least
    min_share of the area's land (km2: the land of each, by number)."""
    best: dict[int, int] = {}
    for a, i in found:
        if a not in best or km2.get(i, 0.0) > km2.get(best[a], 0.0):
            best[a] = i
    return [(a, i) for a, i in sorted(best.items()) if km2.get(a) and km2.get(i, 0.0) >= min_share * km2[a]]


def osm_key(identifier: str) -> str | None:
    """The OpenStreetMap object of an identifier, such as r270009 for osm:r270009 or osm:r1973199#county."""
    m = OSM_ID.match(identifier or "")
    return f"{m[1]}{m[2]}" if m else None


def _holds(longer: str, shorter: str) -> bool:
    """Whether a name holds another as whole words, made plain."""
    a, b = normalise(longer), normalise(shorter)
    return bool(b) and f" {b} " in f" {a} "


def official(record: dict, tags: dict) -> tuple[str, str] | None:
    """The area's new English and local names from its OpenStreetMap tags, or None when it keeps its own."""
    name = record.get("name") or ""
    local = record.get("local_name") or name
    english = (tags.get("official_name:en") or "").strip()
    own = (tags.get("official_name") or "").strip()
    if not english and own and name == local:
        english = own   # the English name is the area's own, so its official name is English too
    if not english or not _holds(english, name) or normalise(english) == normalise(name):
        return None
    new_local = own if own and _holds(own, local) and normalise(own) != normalise(local) else local
    if new_local == local and local == name:
        new_local = english
    return english, new_local


def rename(records: list[dict], found: list[tuple[int, int]], tags: dict[str, dict]) -> tuple[list[str], int]:
    """Gives each area found its official name, in place. Returns the log's lines and how many were renamed."""
    lines, renamed = [], 0
    for a, i in found:
        r = records[a]
        key = osm_key(r["id"])
        got = official(r, tags.get(key) or {}) if key else None
        where = f"{r['name']} ({r['id']}, {r['layer']}), with the island {records[i]['name']} ({records[i]['id']}) in it"
        if got is None:
            have = (tags.get(key) or {}).get("official_name:en") or (tags.get(key) or {}).get("official_name")
            lines.append(f"Kept: {where}: " + (f"its official name, {have}, does not hold its name, or is not in "
                                                "English." if have else "OpenStreetMap gives it no official name."))
            continue
        old = r["name"]
        r["name"], r["local_name"] = got
        renamed += 1
        lines.append(f"Renamed: {where}, to {r['name']}" + (f", local name {r['local_name']}"
                                                             if r["local_name"] != r["name"] else "")
                     + f". It was {old}.")
    return lines, renamed


# Reading the official names from the planet file, in a short-lived process -----------------------------------------

def read(gol: Path, boxes: dict[str, list[float]]) -> dict[str, dict]:
    """The name tags of each OpenStreetMap area named by its key, such as r270009, looked for among the areas with
    an official name in its box (west, south, east, north), so the planet file's index is used: looking an object up
    by its number alone reads the whole file each time. An area not found is left out."""
    import geodesk

    world = geodesk.Features(str(gol))
    areas = world("a[official_name], a[official_name:en]")
    out = {}
    for key, (w, s, e, n) in boxes.items():
        for f in areas(geodesk.Box(west=w, south=s, east=e, north=n)):
            if f"{'w' if f.is_way else 'r'}{f.id}" == key:
                out[key] = {t: str(f.tags[t]) for t in TAGS if f.tags[t]}
                break
    return out


def main(folder: Path) -> int:
    """The entry point of the short-lived process: python -m mapdata.stages.official_names <folder>."""
    request = json.loads((folder / REQUEST).read_text(encoding="utf-8"))
    got = read(Path(request["gol"]), request["boxes"])
    (folder / READ_FILE).write_text(json.dumps(got, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
                                    encoding="utf-8", newline="\n")
    return 0


def read_planet(ctx, gol: Path, boxes: dict[str, list[float]]) -> dict[str, dict]:
    request = {"gol": str(gol), "boxes": boxes, "version": READ_VERSION}
    ctx.claim(ctx.folder / REQUEST).write_text(json.dumps(request, indent=1), encoding="utf-8", newline="\n")
    ctx.claim(ctx.folder / READ_FILE)
    done = subprocess.run([sys.executable, "-m", "mapdata.stages.official_names", str(ctx.folder)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode != 0 or not (ctx.folder / READ_FILE).is_file():
        raise BuildStopped("Reading the official names from the planet file failed. The end of its output was: "
                           + " ".join((done.stderr or done.stdout or "").splitlines()[-5:]))
    return json.loads((ctx.folder / READ_FILE).read_text(encoding="utf-8"))


# The stage ------------------------------------------------------------------------------------------------------

def run(ctx) -> None:
    s = {**DEFAULTS, **ctx.settings}
    t0 = time.perf_counter()
    rel_path = ctx.previous / REL_FILE
    if not rel_path.is_file():
        raise BuildStopped("The official-names stage needs the relationships stage before it, as it finds the islands "
                           "inside each area from them. Put it after relationships, or after coast-stretches.")
    data = features.read_index(ctx.previous)
    records, shapes = data["records"], data["shapes"]
    rel = {int(k): v for k, v in json.loads(rel_path.read_text(encoding="utf-8")).items()}
    pairs = candidates(records, rel, s["layers"], s["islands_layer"])
    del rel
    shapes_of = features.read_shapes(ctx.previous, shapes, {n for pair in pairs for n in pair})
    found = large_enough(pairs, {n: area_km2(g) for n, g in shapes_of.items()}, float(s["min_share"]))
    wanted = {a: k for a, _i in found if (k := osm_key(records[a]["id"]))}
    boxes: dict[str, list[float]] = {}
    for a, k in sorted(wanted.items(), key=lambda kv: kv[1]):
        w, so, e, n = (float(v) for v in shapes_of[a].bounds)
        old = boxes.get(k, [w, so, e, n])   # an area held in two layers, as Sark is: both its boxes
        boxes[k] = [min(w, old[0]), min(so, old[1]), max(e, old[2]), max(n, old[3])]
    del shapes_of
    tags: dict[str, dict] = {}
    if boxes:
        _src, gol = ctx.source(s.get("source", "planet"))
        ctx.progress.line(f"Reading the official names of {len(boxes):,} areas from the planet file {gol.name} in a "
                          "separate process, searching each area's own box.")
        tags = read_planet(ctx, gol, boxes)
    lines, renamed = rename(records, found, tags)
    features.write_json(ctx.claim(ctx.folder / "features.json"), {"records": records, "shapes": shapes})
    features.keep_file(ctx.previous / "shapes.wkb", ctx.claim(ctx.folder / "shapes.wkb"))
    features.keep_file(rel_path, ctx.claim(ctx.folder / REL_FILE))
    for line in lines:
        ctx.progress.log(line)
    areas = len({a for a, _i in pairs})
    ctx.progress.line(f"Official names: {areas:,} areas share their name with an island inside them that is not the "
                      f"same land; in {len(found):,} the island is at least {float(s['min_share']):.0%} of the land, "
                      f"and {renamed:,} of those take their official name. In {time.perf_counter() - t0:.0f} "
                      "seconds." + (" The log lists each." if found else ""))


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
