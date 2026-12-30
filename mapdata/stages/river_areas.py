"""Stage "river-areas": the water area of a wide river, bank to bank, beside its centre line (a trial).

OpenStreetMap draws a wide river twice: its centre line (waterway=river), which the rivers layer has, and its water
as areas (natural=water with water=river, or the older waterway=riverbank), which every other stage leaves out. For
each river named in the settings, this stage:

1. Reads the water areas tagged as a river that the river's centre line runs through, unsimplified, from the
   planet file in its own process. An area the line never enters, such as a tributary's or a side channel mapped
   apart from it, is not read as this river's.
2. Joins them, and keeps only the stretches at least min_width_m wide: the area is drawn in by half that width and
   out again, which removes anything narrower, a grid square at a time so each is measured in true metres.
3. Takes away the sea, simplifies to tolerance_m, and leaves out parts under min_part_km2 and fills islands under
   min_island_km2.
4. Adds the result as one feature: the river's name, type river, in the layer lakes, whose areas are water in
   every part of TobyMap, so a trial pack needs no change to the application. The centre line stays as it is.

The report, river_areas.json, says for each river the areas read, the corners before and after, the size of the
area, the bytes of its shape, and how many of its line's kilometres run inside the area, inside other water
(such as a reservoir on the river, already a lake), and in no water area at all.

Settings: source (planet), rivers (their feature identifiers), min_width_m, tolerance_m, min_part_km2,
min_island_km2.
"""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import numpy as np
import shapely

from mapdata.pipeline import features
from mapdata.pipeline.errors import BuildStopped
from mapdata.stages import osm_source
from mapdata.stages.clip import polygonal
from mapdata.stages.geodesy import areas_km2

REPORT = "river_areas.json"
LAYER = "lakes"
QUERY = "a[natural=water], a[waterway=riverbank]"
SEAS = ("oceans", "seas")
READ_DEG = 0.5      # the squares the planet file is read in along the line
CELL_DEG = 0.25     # the squares widths are measured in
KM_LAT = 110.574
KM_LON = 111.320


def cells_of(g, size: float) -> list[tuple[float, float, float, float]]:
    """The grid squares of a size in degrees that a shape meets, south to north and west to east."""
    parts = shapely.get_parts(g)
    tree = shapely.STRtree(parts)
    w, s, e, n = shapely.bounds(g)
    out = []
    for j in range(math.floor(s / size), math.floor(n / size) + 1):
        for i in range(math.floor(w / size), math.floor(e / size) + 1):
            box = (i * size, j * size, (i + 1) * size, (j + 1) * size)
            if len(tree.query(shapely.box(*box), predicate="intersects")):
                out.append(box)
    return out


def in_metres(g, lat: float, back: bool = False):
    """A shape in degrees as metres, true near the latitude given; or back again."""
    k = np.array([KM_LON * 1000 * math.cos(math.radians(lat)), KM_LAT * 1000])
    return shapely.transform(g, (lambda c: c / k) if back else (lambda c: c * k))


def is_river(tags: dict) -> bool:
    return tags.get("water") == "river" or tags.get("waterway") == "riverbank"


def wide_part(area, min_width_m: float, cell: float = CELL_DEG):
    """The stretches of an area at least min_width_m wide."""
    half = min_width_m / 2
    out = []
    for box in cells_of(area, cell):
        lat = (box[1] + box[3]) / 2
        edge = 3 * min_width_m / (KM_LAT * 1000) / max(0.1, math.cos(math.radians(lat)))   # so a cell's edge cuts no width
        near = shapely.clip_by_rect(area, box[0] - edge, box[1] - edge, box[2] + edge, box[3] + edge)
        near = shapely.make_valid(near)
        m = shapely.buffer(shapely.buffer(in_metres(near, lat), -half, quad_segs=4), half, quad_segs=4)
        got = polygonal(shapely.intersection(shapely.intersection(in_metres(m, lat, back=True), near),
                                             shapely.box(*box)))
        if not got.is_empty:
            out.append(got)
    # A hair's width closes the joins between the grid squares.
    return polygonal(shapely.make_valid(shapely.union_all(out, grid_size=1e-7))) if out else shapely.Polygon()


def km2(g) -> float:
    if g.is_empty:
        return 0.0
    return float(shapely.area(in_metres(g, (g.bounds[1] + g.bounds[3]) / 2))) / 1e6


def tidy(area, min_part_km2: float, min_island_km2: float):
    """The area without its small parts, and with its small islands filled."""
    out = []
    for p in shapely.get_parts(area):
        p = shapely.Polygon(p.exterior, [r for r in p.interiors if km2(shapely.Polygon(r)) >= min_island_km2])
        if km2(p) >= min_part_km2:
            out.append(p)
    return polygonal(shapely.make_valid(shapely.MultiPolygon(out))) if out else shapely.Polygon()


def km_inside(line, area) -> float:
    """The kilometres of a line inside an area, measured a grid square at a time."""
    if area.is_empty:
        return 0.0
    total = 0.0
    parts = shapely.get_parts(shapely.intersection(line, area))
    for p in parts:
        if p.geom_type.endswith("LineString") and not p.is_empty:
            total += shapely.length(in_metres(p, (p.bounds[1] + p.bounds[3]) / 2)) / 1000
    return total


# Reading --------------------------------------------------------------------------------------------------------

def read_job(source, request: dict, out: Path) -> None:
    """The water areas each river's centre line runs through, whole: a river's, and any other, marked."""
    for n, (rid, wkb) in enumerate(sorted(request["lines"].items())):
        line = shapely.from_wkb(wkb)
        tree = shapely.STRtree(shapely.get_parts(line))
        seen: set[str] = set()
        recs, geoms = [], []
        for box in cells_of(line, READ_DEG):
            for o in source.query(QUERY, box, seen):
                if o.kind != "area" or not len(tree.query(o.shape, predicate="intersects")):
                    continue
                recs.append({"id": o.id, "river": rid, "is_river": is_river(o.tags), "name": o.tags.get("name", ""),
                             "water": o.tags.get("water") or ""})
                geoms.append(polygonal(shapely.make_valid(o.shape)))
        folder = osm_source.box_folder(out, n)
        folder.mkdir(parents=True, exist_ok=True)
        features.save(folder, recs, geoms, osm_source.claimer(request))
        source.say(f"{rid}: {len(recs)} water areas on its line, {sum(r['is_river'] for r in recs)} of them tagged "
                   "as a river.")


# The stage ------------------------------------------------------------------------------------------------------

def run(ctx) -> None:
    s = ctx.settings
    width, tol = float(s["min_width_m"]), float(s["tolerance_m"])
    wanted = list(s["rivers"])
    index = features.read_index(ctx.previous)
    at = {r["id"]: i for i, r in enumerate(index["records"]) if r["layer"] == "rivers" and r["id"] in wanted}
    missing = [r for r in wanted if r not in at]
    if missing:
        raise BuildStopped(f"The rivers layer has no {', '.join(missing)}, so its water cannot be found.")
    lines = {index["records"][i]["id"]: g
             for i, g in features.read_shapes(ctx.previous, index["shapes"], at.values()).items()}
    sea_at = [i for i, r in enumerate(index["records"]) if r["layer"] in SEAS]
    seas = [g for g in features.read_shapes(ctx.previous, index["shapes"], sea_at).values()]
    out = osm_source.run_reading(ctx, "river_areas", {"lines": {k: shapely.to_wkb(g, hex=True)
                                                                for k, g in lines.items()}}, world_level=0)
    raw_r, raw_g = osm_source.load_boxes(out)
    records, geoms, report = [], [], {}
    for rid in wanted:
        line, rec = lines[rid], index["records"][at[rid]]
        mine = [g for r, g in zip(raw_r, raw_g) if r["river"] == rid and r["is_river"]]
        other = [g for r, g in zip(raw_r, raw_g) if r["river"] == rid and not r["is_river"]]
        if not mine:
            raise BuildStopped(f"No water area tagged as a river lies on the line of {rec['name']}.")
        whole = polygonal(shapely.union_all(mine, grid_size=1e-7))
        g = wide_part(whole, width)
        for sea in seas:
            if shapely.intersects(sea, g):
                g = polygonal(shapely.difference(g, sea))
        g = shapely.simplify(g, tol / (KM_LAT * 1000), preserve_topology=True)
        g = tidy(polygonal(shapely.make_valid(g)), float(s["min_part_km2"]), float(s["min_island_km2"]))
        if ctx.earlier.get("coverage") is not None:
            _r, cut, _c = osm_source.clip_to_coverage([{"id": rid}], [g], osm_source.coverage_of(ctx))
            g = cut[0] if cut else shapely.Polygon()
        if g.is_empty:
            raise BuildStopped(f"{rec['name']} is nowhere {width:g} metres wide, so it has no area to add.")
        g = shapely.set_precision(g, 1e-7)
        new = {"id": f"{rid}:area", "layer": LAYER, "name": rec["name"], "type": "river",
               "source_key": s.get("source") or "planet"}
        if rec.get("local_name"):
            new["local_name"] = rec["local_name"]
        records.append(new)
        geoms.append(g)
        total = km_inside(line, shapely.box(*line.bounds).buffer(1))
        in_area, in_river = km_inside(line, g), km_inside(line, whole)
        in_other = km_inside(line, polygonal(shapely.union_all(other, grid_size=1e-7))) if other else 0.0
        report[rid] = {"name": rec["name"], "areas_read": len(mine), "other_water_on_line": len(other),
                       "corners_read": int(shapely.get_num_coordinates(whole)),
                       "corners_kept": int(shapely.get_num_coordinates(g)), "parts": len(shapely.get_parts(g)),
                       "islands": int(sum(shapely.get_num_interior_rings(shapely.get_parts(g)))),
                       "km2": round(float(areas_km2([g])[0]), 2), "shape_bytes": len(shapely.to_wkb(g)),
                       "line_km": round(total, 1), "line_km_in_area": round(in_area, 1),
                       "line_km_in_river_water": round(in_river, 1), "line_km_in_other_water": round(in_other, 1)}
        d = report[rid]
        ctx.progress.line(f"{d['name']}: {len(mine)} river areas joined; {d['corners_read']:,} corners became "
                          f"{d['corners_kept']:,}, in {d['parts']} parts with {d['islands']} islands, "
                          f"{d['km2']:,} km2. Of {d['line_km']:,} km of line, {d['line_km_in_area']:,} km are inside "
                          f"the area {width:g} metres wide or more, {d['line_km_in_river_water']:,} km in river water "
                          f"of any width, and {d['line_km_in_other_water']:,} km in water not tagged as a river.")
    for name in ("features.json", "shapes.wkb"):
        shutil.copyfile(Path(ctx.previous) / name, ctx.claim(Path(ctx.folder) / name))
    features.append(ctx.folder, records, [shapely.to_wkb(g) for g in geoms])
    ctx.claim(Path(ctx.folder) / REPORT).write_text(json.dumps(report, indent=1, ensure_ascii=False),
                                                    encoding="utf-8", newline="\n")
