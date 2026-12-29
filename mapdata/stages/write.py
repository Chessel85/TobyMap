"""Stage "write": write the pack in format 6, with its manifest, attribution and checksum (architecture 8.2 stage 16).

Each area is measured on the ellipsoid and given its layer's rank; the pack
writer (pack_write, moved from spike S2) cuts the shapes into pack tiles.
The manifest lists every source with its licence, attribution and date,
and the attribution record credits each of them (DAT-9, DMT-6). The pack version and the build record are worked
out here (mapdata.pipeline.record; Phase 6, Part 2).
"""
from __future__ import annotations

import math
from pathlib import Path

from mapcore.packs.pack import FORMAT, Pack
from mapdata.pipeline import features, record
from mapdata.pipeline.build import pack_file_name
from mapdata.pipeline.errors import BuildStopped
from mapdata.stages import antimeridian, pack_write
import numpy as np
import shapely

from mapcore.geo import geodesy
from mapcore.store import contents
from mapdata.stages.geodesy import areas_km2


def attribution_text(sources: list[dict]) -> str:
    lines = list(dict.fromkeys(s["attribution"] for s in sources))
    lines += [f"{s['name']}: {s['licence']}, {s['date']}." for s in sources]
    return "\n".join(lines) + "\n"


def one_crossing_each(rel: dict[int, dict]) -> None:
    """Each line's crossings of an area's border with those closer together than the core's ONE_CROSSING_M made
    one (P3-T32d), such as the M3 into Surrey, which crosses Hampshire's border on each carriageway 19 metres
    apart and was stored as crossing twice. Done here, not in the long relationships stage, so only the pack is
    written again; the core keeps the same rule for packs written before."""
    for r in rel.values():
        one_crossing(r)


def one_crossing(r: dict) -> None:
    """one_crossing_each for one feature's relationships (P4-T1m)."""
    if "crossed_at" in r:
        r["crossed_at"] = [[i, [list(p) for p in geodesy.merge_close(pts, geodesy.ONE_CROSSING_M)]]
                           for i, pts in r["crossed_at"]]


def keep_ids_unique(records: list[dict], say, renamed: dict | None = None) -> int:
    """Every id in a pack is different. Two layers can take an area from one OSM object, such as an island
    that is also a region (the world build of P3-T1d stopped at its last step on osm:r1814783), so an id
    already used by a feature of another layer gets the ending "#as-" and the layer's id, and one used
    twice in the same layer gets "#2", "#3" and so on. Each change is listed in the log. Done here, at the
    start of the last stage that every feature passes through, so no layer, now or later, can stop a
    build at its end with a feature given twice. Returns how many ids were changed; each change is also put in
    renamed, by the old id and the layer, if it is given."""
    seen: set[str] = {r["id"] for r in records}
    first: dict[str, str] = {}
    changed = 0
    for r in records:
        fid, layer = r["id"], r["layer"]
        if fid not in first:
            first[fid] = layer
            continue
        new = f"{fid}#as-{layer}" if first[fid] != layer else f"{fid}#2"
        n = 2
        while new in seen:
            n += 1
            new = f"{fid}#as-{layer}#{n}" if first[fid] != layer else f"{fid}#{n}"
        say(f"The id {fid} is used by the layer {first[fid]} and again by the layer {layer}, "
            f"for {r.get('name', 'a feature')}. The second is written as {new}.")
        r["id"] = new
        if renamed is not None:
            renamed[(fid, layer)] = new
        seen.add(new)
        changed += 1
    return changed


def resolve_within(records: list[dict], renamed: dict) -> None:
    """A place's areas it is in (P3-T1j), held by the stages as layer and id, made plain ids: the id the area is
    written with, after keep_ids_unique."""
    for r in records:
        if "within" in r:
            r["within"] = [renamed.get((w["id"], w["layer"]), w["id"]) for w in r["within"]]


# Fields the stages keep for the build only: Wikidata's kinds of each feature, which name the tiers (DP181),
# whether its Wikidata link was matched by name, which the wikidata stage's log lists (P3-T2a), and how many
# Wikimedia sites have it, which counts towards its importance in search (P3-T8a); and the box of the area a place
# was made from, which the relationships stage reads (P4-T17f).
BUILD_ONLY = ("kinds", "wikidata_matched", "sitelinks", "extent")


# Tiers (P3-T17, DP165) ------------------------------------------------------------------------------

TIERS_RECORD = "tiers.yaml"
# Land the build names itself in the Countries layer has no tier: it is said by its type (P3-T2c).
# Land in no county (P3-T28a) has none either: it is said by its type, as it is not a county.
OWN_TYPES = ("disputed land", "unclaimed land", "condominium", "territory", "land in no county")


def tiers_path():
    from mapdata.paths import CONFIG_DIR

    return CONFIG_DIR / TIERS_RECORD


def load_tiers(path=None) -> dict:
    """The tiers record, mapdata/config/tiers.yaml, checked: every tier it gives is one of its tiers."""
    import yaml

    data = yaml.safe_load((path or tiers_path()).read_text(encoding="utf-8")) or {}
    order = list(data.get("tiers") or [])
    given = list((data.get("layers") or {}).values())
    for entry in (data.get("countries") or {}).values():
        given += [v for k, v in entry.items() if k in ("countries", "regions", "counties")]
    given += [e["tier"] for e in (data.get("areas") or {}).values()]
    unknown = sorted({t for t in given if t not in order})
    if unknown:
        raise ValueError(f"The tiers record gives the tiers {', '.join(unknown)}, which are not in its list of "
                         f"tiers: {', '.join(order)}.")
    return {"tiers": order, "layers": dict(data.get("layers") or {}),
            "countries": dict(data.get("countries") or {}), "areas": dict(data.get("areas") or {}),
            "names": corrected({str(k): names_entry(v) for k, v in (data.get("names") or {}).items()},
                               data.get("corrected_names") or {})}


def corrected(names: dict[str, dict], corrections: dict) -> dict[str, dict]:
    """The tier names with those put right by hand over them (P6-T79): a layer's name, or named areas. "areas"
    adds to the names its areas have one by one, and "areas_only" takes their place, so an empty one clears them."""
    for country, given in corrections.items():
        entry = names.setdefault(str(country), {})
        entry.update({k: given[k] for k in ("regions", "counties") if given.get(k)})
        if "areas_only" in given:
            entry.pop("areas", None)
        for key in ("areas_only", "areas"):
            own = names_entry({"areas": given.get(key)}).get("areas")
            if own:
                entry["areas"] = {**entry.get("areas", {}), **own}
    return names


def names_entry(entry) -> dict:
    """A country's tier names (DP181), with its areas named one by one as {area id: name}: the record groups them
    as {name: [area ids]}."""
    from mapdata.stages.tier_names import from_record

    return from_record(entry)


def fingerprint_extra(stage: dict) -> dict:
    """The tiers record is part of what the writing stage reads, so changing it writes the pack again."""
    return {"tiers": tiers_path().read_text(encoding="utf-8")}


# What a level is called where no name is known for it (P6-T79, DP301). Given by the build, not the application, so
# a pack written before it still says its own words.
NO_NAME = {"regions": "first-level division", "counties": "second-level division"}


def give_tiers(records: list[dict], tiers: dict) -> dict[str, int]:
    """Give each area of the layers in the tiers record its tier (P3-T17): its own from the record's areas, or
    its country's for its layer, or its layer's. A region used as its own county takes its region's tier.
    Returns how many areas have each tier."""
    by_id = {r["id"]: r for r in records}

    def country_of(r):
        for _ in range(4):   # a county's parent is its region, whose parent is its country
            if r is None or r["layer"] == "countries":
                break
            r = by_id.get(r.get("parent"))
        # A country's distant part, such as Hawaii, keeps its country's tiers and their names (DP191).
        return (r.get("sovereign_id") or r["id"]) if r is not None and r["layer"] == "countries" else None

    def names_of(r):
        """The names of the levels where an area is: its country's own, or for a part of a country with none, the
        country's. A territory never takes them: Guam is not a state of the United States (P6-T79)."""
        for _ in range(4):
            if r is None or r["layer"] == "countries":
                break
            r = by_id.get(r.get("parent"))
        if r is None or r["layer"] != "countries":
            return {}
        names = tiers.get("names", {})
        if r["id"] in names or r.get("status") not in (None, "integral part"):
            return names.get(r["id"]) or {}
        return names.get(r.get("sovereign_id")) or {}

    # Land in no county takes its country's word for its counties (P3-T28a): "Part of Scotland in no council area".
    for r in records:
        if r.get("type") == "land in no county" and r.get("name", "").endswith(" in no county"):
            word = names_of(r).get("counties")
            if word and word != "county":
                r["name"] = r["name"].removesuffix("county") + word

    counts: dict[str, int] = {}
    order = {"countries": 0, "regions": 1, "counties": 2}
    for r in sorted((r for r in records if r["layer"] in tiers["layers"] and r.get("type") not in OWN_TYPES),
                    key=lambda r: order.get(r["layer"], 3)):
        own = tiers["areas"].get(r["id"])
        if own:
            tier = own["tier"]
        elif r.get("type") == "region used as county" and by_id.get(r.get("parent"), {}).get("tier"):
            tier = by_id[r["parent"]]["tier"]
        else:
            country = tiers["countries"].get(country_of(r)) or {}
            tier = country.get(r["layer"]) or tiers["layers"][r["layer"]]
        r["tier"] = tier
        counts[tier] = counts.get(tier, 0) + 1
        # The tier's name in its country, from Wikidata (DP181), such as "state" for Kansas.
        named = names_of(r)
        word = (named.get("areas") or {}).get(r["id"]) or (named.get(r["layer"]) if not own else None)
        if not word and not own and country_of(r) not in tiers["countries"]:
            word = NO_NAME.get(r["layer"])
        if word and r.get("type") != "region used as county":
            r["tier_name"] = word
        elif r.get("type") == "region used as county" and by_id.get(r.get("parent"), {}).get("tier_name"):
            r["tier_name"] = by_id[r["parent"]]["tier_name"]
    # A country's distant part takes the tier of the area it is named from, so Hawaii is said as a state of the
    # United States (DP191); the regions and counties are given theirs above, after the countries.
    for r in records:
        named = by_id.get(r.get("named_from")) if r["layer"] == "countries" else None
        if named is None or not named.get("tier") or r.get("type") in OWN_TYPES:
            continue   # a territory, such as Puerto Rico, is said by its type and has no tier, as above
        counts[r["tier"]] -= 1
        r["tier"] = named["tier"]
        counts[r["tier"]] = counts.get(r["tier"], 0) + 1
        r.pop("tier_name", None)
        if named.get("tier_name"):
            r["tier_name"] = named["tier_name"]
    return counts


AREA_BATCH = 200_000   # parts measured together


def _areas_batch(geoms: list) -> list[float]:
    """Each shape's area: its parts measured together, and each shape's added in order, so the sums are the
    same as measuring each shape's parts on their own."""
    geoms = [shapely.from_wkb(g) if isinstance(g, bytes) else g for g in geoms]
    parts, which = shapely.get_parts(np.array(geoms, dtype=object), return_index=True)
    each = areas_km2(parts)
    bounds = np.searchsorted(which, np.arange(len(geoms) + 1))
    return [float(each[bounds[i]:bounds[i + 1]].sum()) for i in range(len(geoms))]


ALONE_POINTS = 50_000   # a shape with more points has its parts measured in jobs of their own


def part_chunks(g):
    """A large shape's parts in chunks to measure: up to about ALONE_POINTS points, each invalid part alone. Gives
    (index of the first part, the parts, whether they are valid, their points)."""
    parts = shapely.get_parts(g)
    valid = shapely.is_valid(parts)
    first, n = 0, 0
    for k in range(len(parts) + 1):
        if k == len(parts) or (k > first and (not valid[k] or not valid[k - 1] or n > ALONE_POINTS)):
            yield first, parts[first:k], bool(valid[first:k].all()), n
            first, n = k, 0
        if k < len(parts):
            n += int(shapely.get_num_coordinates(parts[k]))


def start_slow_areas(geoms: list, executor) -> dict:
    """Start measuring, at once, each invalid part of more than ALONE_POINTS points, which GEOS repairs as it
    measures: the world's Indian Ocean has one, of 575,739 points and 22,037 holes, which takes 12 minutes on
    its own. The areas are needed only for the feature records, at the end, so the other steps go on beside it
    in the other workers. Returns the jobs started, by feature and first part, for feature_areas_km2."""
    if executor is None:
        return {}
    early = {}
    for i, g in enumerate(geoms):
        if shapely.get_num_coordinates(g) > ALONE_POINTS:
            for first, parts, valid, n in part_chunks(g):
                if not valid and n > ALONE_POINTS:
                    early[(i, first)] = executor.submit(_areas_job, ("parts", i, first,
                                                                     [shapely.to_wkb(q) for q in parts]))
    return early


def finish_areas(out: list, pending: dict, early: dict) -> list[float]:
    """The areas of feature_areas_km2, with the parts started early by start_slow_areas added in, each shape's
    parts' areas summed in order."""
    for (i, first), future in early.items():
        _w, _i, _first, areas = future.result()
        pending[i][first] = areas
    for i, pieces in pending.items():
        each = np.concatenate([pieces[k] for k in sorted(pieces)]) if pieces else np.zeros(0)
        out[i] = float(each.sum())
    return out


def feature_areas_km2(geoms: list, executor=None, workers: int = 1, batch: int = AREA_BATCH,
                      early: dict | None = None) -> tuple[list, dict]:
    """Each shape's area on the ellipsoid, in batches of about `batch` parts, in the workers when there is an
    executor. One shape at a time took 49 seconds for the Western Europe trial's 161,000 features (P3-T1k).

    With workers, a shape of more than ALONE_POINTS points has its parts measured in jobs of their own, a few
    parts to a job and each invalid part alone, the largest first; its parts' areas are then added in order, as
    when measured together, so the sums are the same. Parts started early by start_slow_areas are left out: then the areas of the shapes
    they belong to are None, and finish_areas, given the second value returned, completes them. GEOS repairs an invalid polygon as it measures it, which
    is slow: one shape at a time, the world's Indian Ocean took 714 seconds, the South Pacific 194 and the
    South Atlantic 53, of about 1,170 seconds for all the world's features."""
    points, parts_of = [], []   # one pass, as the shapes may be read from disk each time (P4-T1l)
    for g in geoms:
        points.append(int(shapely.get_num_coordinates(g)))
        parts_of.append(max(1, int(shapely.get_num_geometries(g))))
    if executor is not None:   # enough batches to keep every worker busy
        batch = max(1, min(batch, sum(parts_of) // (workers * 4) + 1))
    big = {i for i, n in enumerate(points) if n > ALONE_POINTS} if executor is not None else set()
    spans, start = [], 0
    while start < len(geoms):
        end, n = start, 0
        while end < len(geoms) and end not in big and (n == 0 or n < batch):
            n += parts_of[end]
            end += 1
        if end > start:
            spans.append((start, end))
        start = max(end, start + 1) if end == start else end
    if executor is None:
        return [a for s, e in spans for a in _areas_batch(geoms[s:e])], {}
    early = early or {}
    from mapdata.stages.pack_write import run_within_budget

    jobs, cost = [], []
    for s, e in spans:
        jobs.append(("shapes", s, e))
        cost.append(sum(points[s:e]))
    for i in sorted(big):
        for first, parts, valid, n in part_chunks(geoms[i]):
            if (i, first) not in early:
                jobs.append(("parts", i, first, parts))
                cost.append(n + (0 if valid else 10 * n))
    order = sorted(range(len(jobs)), key=lambda j: -cost[j])

    def make(job):
        if job[0] == "shapes":
            if hasattr(geoms, "blobs"):   # as stored: the same bytes as encoding each again
                return ("shapes", job[1], geoms.blobs(job[1], job[2]))
            return ("shapes", job[1], [shapely.to_wkb(g) for g in geoms[job[1]:job[2]]])
        return ("parts", job[1], job[2], [shapely.to_wkb(g) for g in job[3]])

    out: list = [None] * len(geoms)
    part_areas: dict[int, dict[int, np.ndarray]] = {i: {} for i in big}
    for result in run_within_budget(executor, _areas_job, [jobs[j] for j in order], make, [0] * len(jobs), 0,
                                    workers):
        if result[0] == "shapes":
            _w, s, areas = result
            out[s:s + len(areas)] = areas
        else:
            _w, i, first, areas = result
            part_areas[i][first] = areas
    if not early:
        return finish_areas(out, part_areas, {}), {}
    return out, part_areas


def _areas_job(job):
    if job[0] == "shapes":
        _w, s, blobs = job
        return "shapes", s, _areas_batch(blobs)
    _w, i, first, blobs = job
    return "parts", i, first, areas_km2(np.array([shapely.from_wkb(b) for b in blobs], dtype=object))


def held_layers(levels: list[dict], max_zoom_km: dict[str, float | None]) -> dict[int, set[str]]:
    """The layers each drawing level holds. The application draws a zoom from the drawing level with the
    smallest view_km at or above it, and from the exact pack tiles at EXACT_BELOW_KM or closer, so a level
    serves the zooms above the next finer level's view_km. A layer whose zoom range ends at or below that
    can never be seen from the level, and is left out of it: in the world pack, the 98,000 bays and straits
    that are places, visible only to 100 km, were decoded with every map at a wide zoom, which took seconds."""
    from mapcore.render.scene import EXACT_BELOW_KM

    out, below = {}, EXACT_BELOW_KM
    for lv in sorted(levels, key=lambda d: d["view_km"]):
        out[lv["id"]] = {k for k, top in max_zoom_km.items() if top is None or top > below}
        below = lv["view_km"]
    return out


def _simplify_job(job) -> tuple[int, str, list]:
    """One layer at one drawing level, simplified in a worker: (level id, layer, WKB or None for each shape)."""
    from mapdata.stages import drawing_levels

    level_id, layer, blobs, tolerance_m, min_km2, together = job
    shapes = drawing_levels.simplify_layer([shapely.from_wkb(b) for b in blobs], tolerance_m, min_km2,
                                           together=together)
    return level_id, layer, [None if g is None else shapely.to_wkb(g) for g in shapes]


def drawing_shapes(records, geoms, levels, say, apart=frozenset(), held=None, executor=None,
                   workers: int = 1) -> dict[int, list]:
    """The simplified shape of every feature at each drawing level, each layer simplified as one coverage,
    except the layers in apart, whose areas are simplified one by one. A layer a level does not hold, by
    held, has no shapes there. With an executor, each layer at each level is a job for the workers, the
    largest first: one after another, they took 54 seconds of the Western Europe trial's writing (P3-T1k)."""
    import time

    from mapdata.stages import drawing_levels

    t = time.perf_counter()
    from mapdata.stages.pack_write import wkb_of

    pts = [int(shapely.get_num_coordinates(g)) for g in geoms]   # one pass (P4-T1l)
    order = list(dict.fromkeys(r["layer"] for r in records))
    members = {layer: [i for i, r in enumerate(records) if r["layer"] == layer] for layer in order}
    out = {lv["id"]: [None] * len(geoms) for lv in levels}
    jobs = [(lv, layer) for lv in levels for layer in order if held is None or layer in held[lv["id"]]]

    def place(level_id, layer, simplified):
        for i, g in zip(members[layer], simplified):
            out[level_id][i] = geoms[i] if records[i].get("exact") else g   # exact: every point kept (P2-T10b)

    if executor is None:
        for lv, layer in jobs:
            place(lv["id"], layer, drawing_levels.simplify_layer([geoms[i] for i in members[layer]],
                                                                 lv["tolerance_m"], lv["min_km2"],
                                                                 together=layer not in apart))
    else:
        from mapdata.stages.pack_write import run_within_budget

        size = {layer: sum(pts[i] for i in members[layer]) for layer in order}
        jobs.sort(key=lambda j: -size[j[1]])

        def make(job):   # each job's copy of its shapes is made only when it starts, to save memory
            lv, layer = job
            return (lv["id"], layer, [wkb_of(geoms, i) for i in members[layer]], lv["tolerance_m"],
                    lv["min_km2"], layer not in apart)

        # Simplifying a layer takes several times its shapes' memory, so the layers simplified at once hold no
        # more points together than the largest layer: the world's counties are simplified alone, as before.
        budget = max(size.values(), default=0)
        for level_id, layer, simplified in run_within_budget(executor, _simplify_job, jobs, make,
                                                             [size[j[1]] for j in jobs], budget, workers):
            place(level_id, layer, [None if b is None else shapely.from_wkb(b) for b in simplified])
    for lv in levels:
        shapes = out[lv["id"]]
        per_layer = ", ".join(
            f"{layer} {drawing_levels.points([shapes[i] for i in members[layer]]):,}" for layer in order)
        say(f"Drawing level {lv['id']}: simplified to {lv['tolerance_m']:g} metres, parts under {lv['min_km2']:g} "
            f"km2 left out: {sum(pts):,} points down to {drawing_levels.points(shapes):,} "
            f"({per_layer}).")
    say(f"Simplified the {len(levels)} drawing levels in {time.perf_counter() - t:.0f} seconds.")
    return out


LAKE_LAYERS = ("lakes",)   # the water layers the relationships stage measures no coast on (P3-T32g)
LAKE_SHORE_M = 150.0   # an island's outline this close to a lake is shore on it: each is simplified by up to 100 m
EARTH_KM = 6371.0088


def segments_km(a, b) -> np.ndarray:
    """The length of each segment from points a to points b, in longitude and latitude, over the Earth in km."""
    a, b = np.radians(np.asarray(a, dtype=float)), np.radians(np.asarray(b, dtype=float))
    h = (np.sin((b[:, 1] - a[:, 1]) / 2) ** 2
         + np.cos(a[:, 1]) * np.cos(b[:, 1]) * np.sin((b[:, 0] - a[:, 0]) / 2) ** 2)
    return 2 * EARTH_KM * np.arcsin(np.sqrt(np.clip(h, 0.0, 1.0)))


def outer_rings(island) -> list:
    """The coordinates of each outer ring of an island, for shore_km."""
    return [shapely.get_coordinates(r) for r in shapely.get_exterior_ring(shapely.get_parts(island))]


def shore_km(island, water, eps_deg: float, rings: list | None = None) -> float:
    """The length of an island's outline, its outer rings only, within eps_deg of a water area, in km: each ring
    cut into steps no longer than eps_deg, and a step counted when both its ends are that close. `water` is best
    prepared; `rings` is outer_rings(island), given when the same island is measured against many waters.

    Only the outline's segments that come within reach of the water's bounds are cut into steps and tested (P4-T2b):
    a segment wholly beyond them has no step near the water. The steps of the rest are those of the whole ring, as
    each segment is cut on its own, so the length is the same to the last digit. Without this, Great Britain's
    170,904 points were cut and tested for each of England's 170,012 lakes: about 7 hours."""
    w, s, e, n = water.bounds
    reach = eps_deg * 1.001   # a little more, so rounding never drops a segment that has a near step
    lo_x, lo_y, hi_x, hi_y = w - reach, s - reach, e + reach, n + reach
    total = 0.0
    for v in (outer_rings(island) if rings is None else rings):
        if len(v) < 2:
            continue
        x0, x1, y0, y1 = v[:-1, 0], v[1:, 0], v[:-1, 1], v[1:, 1]
        keep = ((np.minimum(x0, x1) <= hi_x) & (np.maximum(x0, x1) >= lo_x)
                & (np.minimum(y0, y1) <= hi_y) & (np.maximum(y0, y1) >= lo_y))
        if not keep.any():
            continue
        # Each run of kept segments, from vertex a to vertex b, cut into steps as the whole ring would be.
        edges = np.diff(np.concatenate(([0], keep.view(np.int8), [0])))
        starts, ends = np.flatnonzero(edges == 1), np.flatnonzero(edges == -1)
        a_parts, b_parts = [], []
        for a, b in zip(starts.tolist(), ends.tolist()):
            c = shapely.get_coordinates(shapely.segmentize(shapely.linestrings(v[a:b + 1]), eps_deg))
            near = shapely.dwithin(water, shapely.points(c), eps_deg)
            both = near[:-1] & near[1:]
            if both.any():
                a_parts.append(c[:-1][both])
                b_parts.append(c[1:][both])
        if a_parts:
            total += float(segments_km(np.concatenate(a_parts), np.concatenate(b_parts)).sum())
    return total


def lake_shores(records: list[dict], geoms: list, relationships: dict[str, dict],
                metres: float = LAKE_SHORE_M) -> int:
    """Each island's shore on each lake round it (P3-T32g, INF-4, DAT-4), stored on the island as "lake_shore" and
    on the lake among its "shores", each [id, km], longest first. An island in a lake is a hole in the lake's
    outline, and lakes are not water to the relationships stage, so nothing else puts it in the lake; the core's
    rule (contents.waters_round) does, from this, when at least half its outline is shore on it. The shore is the
    island's outline within `metres` of the lake, as the two outlines are each simplified on their own. Changes
    `relationships` in place; returns how many island and lake pairs have a shore."""
    lakes = [k for k, r in enumerate(records) if r.get("layer") in LAKE_LAYERS
             and geoms[k] is not None and not geoms[k].is_empty and geoms[k].geom_type.endswith("Polygon")]
    isles = [k for k, r in enumerate(records) if r.get("layer") in contents.ISLE_LAYERS
             and geoms[k] is not None and not geoms[k].is_empty and geoms[k].geom_type.endswith("Polygon")]
    if not lakes or not isles:
        return 0
    arr = np.array([geoms[k] for k in isles], dtype=object)
    tree = shapely.STRtree(arr)
    touched: set[str] = set()
    pairs = 0
    rings: dict[int, list] = {}   # each island's outer rings, taken once
    for k in lakes:
        lake = geoms[k]
        _w, s, _e, n = lake.bounds
        # In degrees of longitude, the widest, so the reach is at least `metres` every way.
        eps = metres / (111_320.0 * max(math.cos(math.radians(max(abs(s), abs(n)))), 0.05))
        shapely.prepare(lake)
        # The islands whose bounds come within eps of the lake's: shore_km gives none a shore whose outline is not
        # near. Testing the distance here too took England 35 minutes, as every lake is inside Great Britain (P4-T2b).
        for h in tree.query(shapely.box(_w - eps, s - eps, _e + eps, n + eps)).tolist():
            if h not in rings:
                rings[h] = outer_rings(arr[h])
            km = round(shore_km(arr[h], lake, eps, rings[h]), 2)
            if km < 0.01:
                continue
            isle, water = records[isles[h]]["id"], records[k]["id"]
            relationships.setdefault(isle, {}).setdefault("lake_shore", []).append([water, km])
            relationships.setdefault(water, {}).setdefault("shores", []).append([isle, km])
            touched.update((isle, water))
            pairs += 1
        shapely.destroy_prepared(lake)
    for i in touched:
        for key in ("lake_shore", "shores"):
            if key in relationships[i]:
                relationships[i][key].sort(key=lambda x: -x[1])
    return pairs


def run(ctx) -> None:
    # The records, and the shapes read from the stage before's folder each time a step needs them, not held: England
    # has millions (P4-T1l).
    index = features.read_index(ctx.previous)
    records = index["records"]
    geoms = features.DiskShapes(ctx.previous, index["shapes"])
    del index
    try:
        _run(ctx, records, geoms)
    finally:
        geoms.close()


def _run(ctx, records, geoms) -> None:
    from mapdata.stages import relationships as relmod

    renamed: dict = {}
    changed = keep_ids_unique(records, ctx.progress.log, renamed)
    resolve_within(records, renamed)
    if changed:
        ctx.progress.line(f"Ids used twice, written with an ending so every id is different: {changed}. "
                          "The log lists them.")
    # From the relationships stage, by each feature's index (P3-T3), read straight into their form by id (P4-T1l),
    # and set aside on disk, not held: England has millions (P4-T1m). Each line's crossings close together made one;
    # the stretches of coast name their neighbours and waters by identifier (P3-T30b).
    from mapdata.stages import coast_stretches

    ids = [r["id"] for r in records]
    index_of = {fid: i for i, fid in enumerate(ids)}

    def change(rel):
        one_crossing(rel)
        coast_stretches.with_ids_one(rel, ids)

    rel_by_id = relmod.load_store(ctx.previous, ids, index_of, ctx.folder, change)
    try:
        _run_with(ctx, records, geoms, rel_by_id, ids, index_of)
    finally:
        if rel_by_id is not None:
            rel_by_id.close()


def _run_with(ctx, records, geoms, rel_by_id, ids, index_of) -> None:
    if rel_by_id is not None and not rel_by_id:
        rel_by_id = None   # as before: a file with no relationships is as none
    if rel_by_id is not None:   # P3-T32g: the islands' shores on the lakes, for the islands in each lake
        import time

        t = time.perf_counter()
        pairs = lake_shores(records, geoms, rel_by_id)
        ctx.progress.line(f"Measured the islands' shores on the lakes: {pairs:,} islands with a shore on a lake, "
                          f"in {time.perf_counter() - t:.0f} seconds.")
    tiers = load_tiers()
    counts = give_tiers(records, tiers)
    if counts:
        ctx.progress.line("Tiers given, from the tiers record: " + "; ".join(
            f"{t.replace('_', ' ')}, {counts[t]:,}" for t in tiers["tiers"] if t in counts) + ".")
    # The search index (P3-T8a) is made with the feature records; the sites are kept for it first.
    search = {"sites": {r["id"]: int(r["sitelinks"]) for r in records if r.get("sitelinks")},
              "settings": ctx.settings.get("search") or {}}
    for r in records:   # what earlier stages kept for the build only, not for the pack
        for key in BUILD_ONLY:
            r.pop(key, None)
    used = {r.pop("source_key") for r in records if "source_key" in r} or set(ctx.pack.sources)
    # Wikidata's facts are added to features made from other sources, so it is credited when any feature has them.
    if any(r.get("facts") for r in records):
        used |= {st["source"] for st in ctx.pack.stages if st["stage"] == "wikidata" and st.get("source")}
    sources = [{"name": s.name, "licence": s.licence, "attribution": s.attribution,
                "date": s.data_date(ctx.source_paths[k])}
               for k, s in ctx.pack.sources.items() if k in used]
    # Each part is measured about its own centre and the areas added: no need to move parts across the 180
    # degree line first, which took hours for an ocean of 400,000 parts.
    from mapdata import parallel

    with parallel.pool(ctx.workers) as executor:
        pool = None if ctx.workers == 1 else executor
        write_with(ctx, records, geoms, sources, pool, tiers["tiers"],
                   rel_by_id, search, ids, index_of)   # records become the feature records, in place (P4-T1l)


CROSSINGS_FILE = "crossings.json"   # the line-crossings stage's points (P4-T17be)


def load_crossings(folder, index_of: dict[str, int]) -> tuple[dict[str, list], int]:
    """The lines crossing or joining each line, for the pack (P4-T17au, DP240), from the line-crossings stage's
    folder: the points where two lines cross ("crosses") or join ("joins": a junction, flowing into, or one line
    ending on the other, kept as "meets"; the PO, 11 December 2026), each kept under both lines as [the other line,
    longitude, latitude, kind or None, by] (Pack.add_crossing_groups). A stretch two lines share ("along") is left
    out. With the number of points left out as one of their lines is not in the pack."""
    import json

    found = json.loads((Path(folder) / CROSSINGS_FILE).read_text(encoding="utf-8"))["crossings"]
    out: dict[str, list] = {}
    left_out = 0
    for c in found:
        relation = c.get("relation")
        if relation not in ("crosses", "joins"):
            continue
        a, b = c["a"], c["b"]
        if a not in index_of or b not in index_of:
            left_out += 1
            continue
        lon, lat = (round(float(v), 7) for v in c["at"])
        by = c.get("by")
        kind = c.get("kind") or None
        if relation == "joins" and kind is None:
            kind = "meets"
        out.setdefault(a, []).append([b, lon, lat, kind, 1 if by == a else 2 if by == b else 0])
        out.setdefault(b, []).append([a, lon, lat, kind, 1 if by == b else 2 if by == a else 0])
    return out, left_out


def coverage_member(ctx, present: list[str]) -> dict:
    """The manifest's coverage (pack-format.md): a world pack's as its settings give it; a regional pack's from its
    coverage stage, with the layers it holds features of, checked: its pack tiles in the grid and sorted, its layers
    all in the pack (P4-T1a). A pack with no coverage stage, such as a trial, keeps its settings' coverage as before.
    A feature's partial and aliases fields pass through to its record as they are."""
    from mapdata.stages import coverage

    cov = ctx.pack.data["coverage"]
    if (cov or {}).get("kind") != "region":
        return cov
    folder = (getattr(ctx, "earlier", None) or {}).get("coverage")
    order = [k for k in ctx.pack.layers if k in present]
    return coverage.manifest_coverage(cov, coverage.load(folder) if folder is not None else None, order)


def write_with(ctx, records, geoms, sources, executor, tiers: list[str] | None = None,
               relationships: dict | None = None, search: dict | None = None, ids: list[str] | None = None,
               index_of: dict[str, int] | None = None) -> None:
    """The rest of the writing stage, with the pool of workers open for all of it (P3-T1k)."""
    import time

    t = time.perf_counter()
    early = start_slow_areas(geoms, executor)
    if early:
        ctx.progress.line(f"Measuring {len(early)} large invalid parts of features on the ellipsoid in the "
                          "background, as GEOS repairs them as it measures them, which is slow.")
    areas, pending = feature_areas_km2(geoms, executor, ctx.workers, early=early)
    for r in records:
        r["rank"] = ctx.pack.layers[r["layer"]].rank
    ctx.progress.line(f"Measured {len(records):,} features on the ellipsoid in {time.perf_counter() - t:.0f} seconds"
                      + (", but for the parts in the background." if early else "."))

    def set_areas():
        waited = time.perf_counter()
        for r, km2 in zip(records, finish_areas(areas, pending, early) if early else areas):
            r["area_km2"] = round(km2, 3)
        if early:
            ctx.progress.line(f"The parts measured in the background were ready after waiting "
                              f"{time.perf_counter() - waited:.0f} seconds.")

    data = ctx.pack.data
    levels = [{"id": n, **lv} for n, lv in enumerate(ctx.settings.get("drawing_levels") or [])]
    # A layer that is not painted, such as the continents or the mountain ranges, may have areas that overlap,
    # so its areas are simplified one by one, not as a coverage (P3-T1e).
    apart = frozenset(k for k, layer in ctx.pack.layers.items() if dict(layer.shown).get("fill") == "none")
    present = list(dict.fromkeys(r["layer"] for r in records))
    coverage = coverage_member(ctx, present)   # checked before the long steps, so a fault stops the stage at once
    tops = {k: (None if dict(ctx.pack.layers[k].shown).get("max_zoom_m") is None
                else dict(ctx.pack.layers[k].shown)["max_zoom_m"] / 1000.0) for k in present}
    held = held_layers(levels, tops)
    for lv in levels:   # in the manifest, so the application knows to look elsewhere for a layer left out
        lv["layers"] = [k for k in present if k in held[lv["id"]]]
        left = [k for k in present if k not in held[lv["id"]]]
        if left:
            ctx.progress.line(f"Drawing level {lv['id']} leaves out {', '.join(left)}, as they cannot be seen "
                              f"at the zooms it serves.")
    drawing_geoms = (drawing_shapes(records, geoms, levels, ctx.progress.line, apart, held, executor, ctx.workers)
                     if levels else None)
    built = record.build_record(ctx.pack.text, ctx.source_paths.get("world-pack"))
    version = record.next_version(data["name"], int(built["written"][:4]), FORMAT, record.published_catalogue(
        ctx.folders.own if ctx.folders is not None else None, ctx.claim, ctx.progress.line))
    ctx.progress.line(f"This is pack version {version}.")
    manifest = {"name": data["name"], "title": data["title"], "description": str(data.get("description") or data["title"]),
                "whats_new": str(data.get("whats_new") or ""), "version": version, "build": built,
                "coverage": coverage, "drawing_levels": levels, "sources": sources}
    # The order of the tiers, highest first, for the order of the areas at a point (P3-T17).
    manifest["tiers"] = list(tiers or [])
    # Whether each water's "held" and "counts" take in the islands in it by their shore (P3-T32g).
    manifest["islands_in_water"] = bool(relationships)
    layers = [layer.definition() for k, layer in ctx.pack.layers.items()
              if any(r["layer"] == k for r in records)]
    crossings = None
    folder = (getattr(ctx, "earlier", None) or {}).get("line-crossings")
    if folder is not None and (Path(folder) / CROSSINGS_FILE).is_file():
        crossings, left_out = load_crossings(folder, index_of if index_of is not None
                                             else {r["id"]: i for i, r in enumerate(records)})
        ctx.progress.line(f"Read where lines cross or join: {sum(len(v) for v in crossings.values()) // 2:,} points"
                          + (f"; {left_out:,} left out, as a line of each is not in the pack." if left_out else "."))
    network = network_records(ctx, index_of if index_of is not None else {r["id"]: i for i, r in enumerate(records)})
    path = ctx.folder / pack_file_name(data["name"])
    from mapcore.packs.pack import checksum_path

    ctx.claim(path)
    ctx.claim(checksum_path(path))
    pack_write.write(path, manifest, records, geoms, ctx.workers, say=ctx.progress.line, layers=layers,
                     attribution=attribution_text(sources), drawing_geoms=drawing_geoms, executor=executor,
                     before_records=set_areas, relationships=relationships, search=search, in_place=True,
                     ids=ids, index_of=index_of, records_first=not early, crossings=crossings, network=network)
    check_parts(path)
    ctx.progress.line(f"Checked that every part of format {FORMAT} is in the pack.")


def check_parts(path: Path) -> None:
    """Stops the build if the pack written lacks any part of the format (Phase 6, Part 2, section 4)."""
    with Pack(path, check_app=False) as p:
        gone = p.missing_parts()
    if gone:
        raise BuildStopped(f"The pack {path.name} was written without all that format {FORMAT} holds: "
                           + "; ".join(gone[:10]) + ". This is a fault in the pack builder, not in the settings.")


def network_records(ctx, index_of: dict[str, int]):
    """The network part of the pack (P5-T1i, design 6): (records, head) for PackWriter.add_network, from the network
    stage's files, one network type at a time, cut into network records at the tile level of the write stage's
    setting network_tile_level (13 unless it says otherwise; 10 in the world pack); None when no network stage ran.
    A link's or stop point's feature that is not in the pack is stored with none, and counted in the log."""
    from mapcore.packs import network as packnet
    from mapdata.stages import network as stage

    folder = (getattr(ctx, "earlier", None) or {}).get("network")
    if folder is None:
        return None
    folder = Path(folder)
    level = int(ctx.settings.get("network_tile_level", packnet.TILE_LEVEL))
    order = [t for t in stage.NETWORK_TYPES + ("coast",) if (folder / f"network-{t}.json").is_file()]
    order += sorted(p.name[len("network-"):-len(".json")] for p in folder.glob("network-borders-*.json"))
    types: dict[str, dict] = {}

    def records():
        for network_type in order:
            head, columns = stage.load_columns(folder, f"network-{network_type}")
            features = [f if f in index_of else None for f in head["feature_ids"]]
            missing = sum(1 for f in features if f is None)
            made = 0
            for x, y, data in packnet.split(columns, head["names"], features, level):
                made += 1
                yield network_type, x, y, data
            types[network_type] = packnet.about(network_type, head, made)
            ctx.progress.line(f"Stored the {network_type} network: {head['junctions']:,} junctions, "
                              f"{head['links']:,} links and {head.get('stop_points', 0):,} stop points, in "
                              f"{made:,} network records at tile level {level}"
                              + (f"; {missing:,} of its features are not in the pack, so are stored as none."
                                 if missing else "."))

    return records(), lambda: packnet.network_record(level, types)
