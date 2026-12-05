"""Stage "line-crossings": where lines cross or join each other, with the kind OpenStreetMap gives each, a trial on
the Hampshire and Isle of Wight pack (P4-T17be, DP232; DAT, INF-6).

Every line layer of the pack is read from the stage before: rivers, streams, roads, main roads, streets, paths and
railways. A crossing or joining is a point where two features' lines meet:

* Their lines cross or touch there, or
* one line's end comes within meet_m (3 metres) of the other line, as each line is simplified to 2 metres and a side
  street's end may stop just short of the road it joins.

Points of one pair of features closer than merge_m (5 metres) are one. A feature never crosses itself, and the parts
of one street in two layers (part_of, P4-T17c) are not said to join each other. Where two lines run along each other
for a stretch, such as a path on a road, the stretch is one point, at its middle, with the relation "along"; stretches
of one pair within twin_m (60 metres) of each other are one. Crossings of one pair of the same kind within twin_m of
each other are one too: a dual carriageway's two sides, or a railway's two tracks, crossing a river.

The kind of each point, from OpenStreetMap, read from the planet file within the coverage: the sections of road,
railway or waterway marked bridge, tunnel (tunnel=culvert is a culvert) or ford, and the nodes marked as a level
crossing (railway=level_crossing or crossing) or a ford. A section counts only for the feature it belongs to: by its
way number, for a feature whose way numbers the osm-streets or osm-waterways stage kept (ways.json), else when both
its ends lie within near_m (4 metres) of the feature's line. Where two roads, two railways or two waterways meet, the point must
be inside the section, not within near_m of its end, so a junction at the end of a bridge is a junction; a road over
a river may cross it at the very end of a short bridge, as at Winchester's City Bridge. In order:

* level crossing: a level crossing node within near_m, one of the two a railway.
* ford: a ford section of either, or a ford node within near_m, one of the two a river or stream.
* culvert, tunnel or bridge: a section of either. "by" is the feature in the culvert or tunnel, or on the bridge.
* With no kind marked: two roads, streets or paths (or two railways) meet at a junction; a river or stream whose end
  is on another flows into it, whatever its sections are marked, as a stream may leave a culvert where it ends ("by" is the one flowing in, as each waterway is kept in the direction the water
  flows); anything else has no kind, which the report counts as not given.

The relation of each point: "crosses" for a level crossing, ford, culvert, tunnel or bridge, or with no kind where
both lines go on; "joins" for a junction or flowing into, or with no kind where one line ends there; "along" for a
stretch shared. Joinings are kept so Phase 5's driving can build on them.

The stage writes crossings.json (each point: the two features' identifiers, the point, kind, relation and by) and
line_crossings.json (the counts: by pair of layers, by kind and relation, how often OpenStreetMap gives the kind, and
the bytes the points would add to the pack). The features of the stage before are kept unchanged. The writing stage
reads crossings.json and stores the crossings, not the joinings, for Crossed by (P4-T17au, DP240).
"""
from __future__ import annotations

import json
import math
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np
import shapely

from mapdata.pipeline import features
from mapdata.stages import osm_source

REPORT = "line_crossings.json"
CROSSINGS = "crossings.json"
METRES_PER_DEGREE = 111_320.0
MEET_M = 3.0
NEAR_M = 4.0
MERGE_M = 5.0
TWIN_M = 60.0
# Lines are searched as pieces of at most this many points, so a road joined into one feature hundreds of
# kilometres long, such as the A1, is not measured whole against every line inside its box (P4-T17at).
PIECE_POINTS = 32
# The sections and nodes that give a kind. As in GeoDesk, [bridge] is a bridge tag with a value other than "no".
QUERY = "w[bridge], w[tunnel], w[ford], n[ford], n[railway=level_crossing,crossing]"
NETS = ("highway", "railway", "waterway")
ROAD_LAYERS = frozenset({"roads", "main-roads", "streets", "paths"})
RAIL_LAYERS = frozenset({"railways"})
WATER_LAYERS = frozenset({"rivers", "streams"})
NET_OF = {**{k: "highway" for k in ROAD_LAYERS}, **{k: "railway" for k in RAIL_LAYERS},
          **{k: "waterway" for k in WATER_LAYERS}}
CROSSING_KINDS = ("level crossing", "ford", "culvert", "tunnel", "bridge")
JOINING_KINDS = ("junction", "flows into")
KINDS = CROSSING_KINDS + JOINING_KINDS
RELATIONS = ("crosses", "joins", "along")
# The bytes each point would take in the pack: two feature table numbers (4 bytes each), the point as two 32-bit
# whole numbers of ten-millionths of a degree, and one byte each for the kind and for the relation with by.
POINT_BYTES = 4 + 4 + 4 + 4 + 1 + 1


def tag_of(kind: str, tags: dict) -> tuple[str, str] | None:
    """The kind a section or node gives, and its network (highway, railway or waterway; "" for a node), or None
    for one that gives none: a bridge of a building, or a tag of "no"."""
    def on(key):
        v = (tags.get(key) or "").strip()
        return v and v != "no"

    if kind == "node":
        if (tags.get("railway") or "") in ("level_crossing", "crossing"):
            return "level crossing", ""
        return ("ford", "") if on("ford") else None
    net = next((n for n in NETS if tags.get(n)), None)
    if net is None:
        return None
    if on("ford"):
        return "ford", net
    if on("tunnel"):
        return ("culvert" if tags.get("tunnel") == "culvert" else "tunnel"), net
    if on("bridge"):
        return "bridge", net
    return None


def read_job(source, request: dict, out: Path) -> None:
    """The marked sections and nodes, one reading box at a time, unsimplified."""
    seen: set[str] = set()
    boxes = request["reading_boxes"]
    for n, box in enumerate(boxes):
        recs, geoms = [], []
        for o in source.query(QUERY, box, seen):
            if o.kind not in ("way", "node"):
                continue
            found = tag_of(o.kind, o.tags)
            if found is None or o.shape is None or o.shape.is_empty:
                continue
            recs.append({"id": o.id, "tag": found[0], "net": found[1]})
            geoms.append(o.shape)
        osm_source.save_box(request, out, n, recs, geoms)
        source.say(f"Reading box {n + 1} of {len(boxes)}: {len(recs):,} bridges, tunnels, fords, culverts and "
                   "level crossings.")


# Finding the points ---------------------------------------------------------------------------------------------

def _to_metres(xy):
    out = np.empty_like(xy)
    out[:, 0] = xy[:, 0] * np.cos(np.radians(xy[:, 1])) * METRES_PER_DEGREE
    out[:, 1] = xy[:, 1] * METRES_PER_DEGREE
    return out


def metres(geoms) -> np.ndarray:
    """Shapes in degrees as metres east and north, each point's longitude scaled at its own latitude: true to a
    few centimetres over the few metres the stage measures."""
    return shapely.transform(np.asarray(geoms, dtype=object), _to_metres)


def to_degrees(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    lat = y / METRES_PER_DEGREE
    return x / (METRES_PER_DEGREE * np.cos(np.radians(lat))), lat


def _ends(flat: np.ndarray):
    """Every line part's two ends: their points, owners and which end (1 the start, 2 the finish)."""
    parts, owner = shapely.get_parts(flat, return_index=True)
    lines = shapely.get_type_id(parts) == 1
    parts, owner = parts[lines], owner[lines]
    starts, finishes = shapely.get_point(parts, 0), shapely.get_point(parts, -1)
    pts = np.concatenate([starts, finishes])
    return pts, np.concatenate([owner, owner]).astype(np.intp), \
        np.concatenate([np.ones(len(parts), np.int8), np.full(len(parts), 2, np.int8)])


def _pieces(flat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Every line part cut into pieces of at most PIECE_POINTS points, each sharing its first point with the end of
    the one before, and the feature each belongs to. A part that is not a line is one piece as it is."""
    parts, owner = shapely.get_parts(flat, return_index=True)
    is_line = shapely.get_type_id(parts) == 1
    lines, line_owner = parts[is_line], owner[is_line]
    coords = shapely.get_coordinates(lines)
    counts = shapely.get_num_coordinates(lines).astype(np.intp)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]]).astype(np.intp)
    step = PIECE_POINTS - 1
    per_line = np.maximum(1, -(-(counts - 1) // step))   # pieces in each line
    line_of = np.repeat(np.arange(len(lines), dtype=np.intp), per_line)
    nth = np.arange(len(line_of), dtype=np.intp) - np.repeat(np.cumsum(per_line) - per_line, per_line)
    first = starts[line_of] + nth * step
    last = np.minimum(first + step, starts[line_of] + counts[line_of] - 1)
    size = last - first + 1
    piece_of = np.repeat(np.arange(len(first), dtype=np.intp), size)
    at = np.repeat(first - (np.cumsum(size) - size), size) + np.arange(int(size.sum()), dtype=np.intp)
    pieces = shapely.linestrings(coords[at], indices=piece_of)
    return (np.concatenate([pieces, parts[~is_line]]),
            np.concatenate([line_owner[line_of], owner[~is_line]]).astype(np.intp))


def _near(pieces: np.ndarray, piece_owner: np.ndarray, geoms: np.ndarray, distance: float,
          geom_owner: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Each (geometry, feature) pair within distance of each other, searched piece by piece, once each, in order;
    with geom_owner, the geometries are themselves pieces, and pairs are of their features."""
    left, right = shapely.STRtree(pieces).query(geoms, predicate="dwithin", distance=distance)
    left = left if geom_owner is None else geom_owner[left]
    right = piece_owner[right]
    if not len(left):
        return left.astype(np.intp), right.astype(np.intp)
    pairs = np.unique(np.stack([left.astype(np.int64), right.astype(np.int64)], axis=1), axis=0)
    return pairs[:, 0].astype(np.intp), pairs[:, 1].astype(np.intp)


def _candidates(flat, layers, part_of, meet_m):
    """The points where two features meet, before merging: (a, b, x, y, along, shapes) arrays, a < b; shapes holds
    each stretch along, and each other candidate's point."""
    pieces, piece_owner = _pieces(flat)
    left, right = _near(pieces, piece_owner, pieces, meet_m, geom_owner=piece_owner)
    keep = left < right
    left, right = left[keep], right[keep]
    if len(left):
        same = np.array([bool(part_of[a]) and part_of[a] == part_of[b] for a, b in zip(left.tolist(), right.tolist())],
                        dtype=bool)
        left, right = left[~same], right[~same]
    a_parts, b_parts, xs, ys, along, shapes = [], [], [], [], [], []
    # Where the lines cross or touch.
    meet = shapely.intersects(flat[left], flat[right])
    li, ri = left[meet], right[meet]
    inter = shapely.intersection(flat[li], flat[ri])
    parts, idx = shapely.get_parts(inter, return_index=True)
    kinds = shapely.get_type_id(parts)
    for want, is_along in ((0, False), (1, True)):
        sel = kinds == want
        p = parts[sel]
        shapes.append(p)
        if is_along:
            p = shapely.line_interpolate_point(p, 0.5, normalized=True)
        a_parts.append(li[idx[sel]])
        b_parts.append(ri[idx[sel]])
        xs.append(shapely.get_x(p))
        ys.append(shapely.get_y(p))
        along.append(np.full(len(p), is_along))
    # Where one line's end comes within meet_m of another.
    pts, owner, _which = _ends(flat)
    e, f = _near(pieces, piece_owner, pts, meet_m)
    o = owner[e]
    ok = (f != o)
    e, f, o = e[ok], f[ok], o[ok]
    if len(e):
        same = np.array([bool(part_of[a]) and part_of[a] == part_of[b] for a, b in zip(o.tolist(), f.tolist())],
                        dtype=bool)
        e, f, o = e[~same], f[~same], o[~same]
    a_parts.append(np.minimum(o, f))
    b_parts.append(np.maximum(o, f))
    xs.append(shapely.get_x(pts[e]))
    ys.append(shapely.get_y(pts[e]))
    along.append(np.zeros(len(e), dtype=bool))
    shapes.append(pts[e])
    return (np.concatenate(a_parts).astype(np.intp), np.concatenate(b_parts).astype(np.intp),
            np.concatenate(xs), np.concatenate(ys), np.concatenate(along), np.concatenate(shapes))


def _merge(a, b, x, y, along, merge_m):
    """The candidates of one pair closer than merge_m made one: the first in order, a stretch along winning."""
    order = np.lexsort((y, x, ~along, b, a))
    out = []
    start = 0
    n = len(order)
    while start < n:
        i0 = order[start]
        stop = start + 1
        while stop < n and a[order[stop]] == a[i0] and b[order[stop]] == b[i0]:
            stop += 1
        kept: list[int] = []
        for k in order[start:stop].tolist():
            if all(math.hypot(x[k] - x[j], y[k] - y[j]) >= merge_m for j in kept):
                kept.append(k)
        out += kept
        start = stop
    return np.array(sorted(out), dtype=np.intp)


def _twins(keys: list, shapes: np.ndarray, twin_m: float) -> list[list[int]]:
    """The points of one key (pair, relation, kind and by) whose shapes come within twin_m of each other, again and
    again, as groups of indexes; a point with key None is a group of its own."""
    n = len(keys)
    up = list(range(n))

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i

    use = np.array([k is not None for k in keys], dtype=bool)
    idx = np.flatnonzero(use)
    if len(idx):
        left, right = shapely.STRtree(shapes[idx]).query(shapes[idx], predicate="dwithin", distance=twin_m)
        for i, j in zip(idx[left].tolist(), idx[right].tolist()):
            if i < j and keys[i] == keys[j]:
                ti, tj = top(i), top(j)
                if ti != tj:
                    up[max(ti, tj)] = min(ti, tj)
    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(n):
        groups[top(i)].append(i)
    return [groups[k] for k in sorted(groups)]


def find_crossings(records: list[dict], geoms: list, ways_of: dict[str, list[int]], tag_records: list[dict],
                   tag_geoms: list, meet_m: float = MEET_M, near_m: float = NEAR_M, merge_m: float = MERGE_M,
                   twin_m: float = TWIN_M) -> list[dict]:
    """Every point where two of the lines cross or join, each {a, b, at: [lon, lat], kind, relation, by}, a and b
    identifiers in the records' order, by an identifier or None; sorted by a, b and point. Crossings of one pair
    of the same kind within twin_m of each other are one, as a dual carriageway's two sides crossing a river, and so
    are the stretches of one pair along each other: the point nearest their middle is kept, or the middle of the
    longest stretch."""
    n = len(records)
    if n < 2:
        return []
    flat = metres(geoms)
    layers = [r["layer"] for r in records]
    part_of = [r.get("part_of") or "" for r in records]
    a, b, x, y, along, shapes = _candidates(flat, layers, part_of, meet_m)
    if not len(a):
        return []
    keep = _merge(a, b, x, y, along, merge_m)
    a, b, x, y, along, shapes = a[keep], b[keep], x[keep], y[keep], along[keep], shapes[keep]
    points = shapely.points(x, y)

    # Which ends are at each point.
    pts, owner, which = _ends(flat)
    p_i, e_i = shapely.STRtree(pts).query(points, predicate="dwithin", distance=meet_m)
    end_a = np.zeros(len(a), np.int8)
    end_b = np.zeros(len(a), np.int8)
    for p, e in zip(p_i.tolist(), e_i.tolist()):
        if owner[e] == a[p]:
            end_a[p] = max(end_a[p], which[e])
        elif owner[e] == b[p]:
            end_b[p] = max(end_b[p], which[e])

    # The marked sections and nodes near each point.
    ways: dict[int, set[int]] = {}
    for i, r in enumerate(records):
        for fid in [r["id"], *(r.get("aliases") or [])]:
            if fid in ways_of:
                ways[i] = set(int(w) for w in ways_of[fid])
                break
    marks: dict[int, list[tuple[str, int]]] = defaultdict(list)   # point: (kind, index of its feature or -1)
    if tag_records:
        t_flat = metres(tag_geoms)
        t_way = [int(r["id"].split(":w", 1)[1]) if ":w" in r["id"] else None for r in tag_records]
        p_i, t_i = shapely.STRtree(t_flat).query(points, predicate="dwithin", distance=near_m)
        t_starts = shapely.get_point(t_flat, 0)
        t_ends = shapely.get_point(t_flat, -1)
        for p, t in zip(p_i.tolist(), t_i.tolist()):
            tr = tag_records[t]
            if not tr["net"]:   # a node
                marks[p].append((tr["tag"], -1))
                continue
            point = points[p]
            if t_starts[t] is None:
                continue
            pair = {layers[int(a[p])], layers[int(b[p])]}
            if (pair <= ROAD_LAYERS or pair <= RAIL_LAYERS or pair <= WATER_LAYERS) and (
                    shapely.distance(point, t_starts[t]) <= near_m or shapely.distance(point, t_ends[t]) <= near_m):
                continue   # two roads at the section's end, not in it: a junction at the end of a bridge
            for f in (int(a[p]), int(b[p])):
                if NET_OF.get(layers[f]) != tr["net"]:
                    continue
                mine = ways.get(f)
                if mine is not None:
                    belongs = t_way[t] in mine
                else:
                    belongs = shapely.distance(t_starts[t], flat[f]) <= near_m and \
                        shapely.distance(t_ends[t], flat[f]) <= near_m
                if belongs:
                    marks[p].append((tr["tag"], f))

    lon, lat = to_degrees(x, y)
    made = []
    for p in range(len(a)):
        fa, fb = int(a[p]), int(b[p])
        la, lb = layers[fa], layers[fb]
        kind, by = "", None
        pair = {la, lb}
        # A waterway ending on another flows into it, even from a culvert.
        flows = pair <= WATER_LAYERS and bool(end_a[p] or end_b[p])
        kinds_here = [] if flows else marks.get(p, [])
        rail = bool(pair & RAIL_LAYERS)
        water = bool(pair & WATER_LAYERS)
        tags = {k for k, _f in kinds_here}
        if "level crossing" in {k for k, f in kinds_here if f < 0} and rail and not pair <= RAIL_LAYERS:
            kind = "level crossing"
        elif "ford" in tags and water and not pair <= WATER_LAYERS:
            kind = "ford"
            by = next((f for k, f in kinds_here if k == "ford" and f >= 0), None)
        else:
            for want in ("culvert", "tunnel", "bridge"):
                f = next((f for k, f in kinds_here if k == want and f >= 0), None)
                if f is not None:
                    kind, by = want, f
                    break
        if not kind:
            if pair <= ROAD_LAYERS or pair <= RAIL_LAYERS:
                kind = "junction"
            elif pair <= WATER_LAYERS and (end_a[p] or end_b[p]):
                kind = "flows into"
                if end_a[p] == 2:
                    by = fa
                elif end_b[p] == 2:
                    by = fb
                elif end_a[p] == 1:   # a starts on b: b's water flows into it
                    by = fb
                else:
                    by = fa
        if along[p]:
            relation = "along"
        elif kind in CROSSING_KINDS:
            relation = "crosses"
        elif kind in JOINING_KINDS:
            relation = "joins"
        else:
            relation = "joins" if (end_a[p] or end_b[p]) else "crosses"
        made.append({"a": records[fa]["id"], "b": records[fb]["id"],
                     "at": [round(float(lon[p]), 7), round(float(lat[p]), 7)], "kind": kind, "relation": relation,
                     "by": None if by is None else records[by]["id"]})
    keys = [(c["a"], c["b"], c["relation"], c["kind"], c["by"]) if c["relation"] != "joins" else None for c in made]
    out = []
    for group in _twins(keys, shapes, twin_m):
        if len(group) == 1:
            out.append(made[group[0]])
        elif made[group[0]]["relation"] == "along":
            out.append(made[max(group, key=lambda i: (shapely.length(shapes[i]), -i))])
        else:
            mx, my = float(np.mean(x[group])), float(np.mean(y[group]))
            out.append(made[min(group, key=lambda i: (math.hypot(x[i] - mx, y[i] - my), i))])
    order = {r["id"]: i for i, r in enumerate(records)}
    out.sort(key=lambda c: (order[c["a"]], order[c["b"]], c["at"]))
    return out


# The report -----------------------------------------------------------------------------------------------------

def pair_name(la: str, lb: str) -> str:
    x, y = sorted((la, lb))
    return f"{x} and {y}"


def counts(found: list[dict], layer_of: dict[str, str], tags_read: dict[str, int]) -> dict:
    """The report's counts: by pair of layers, by kind and by relation; for each pair, how many crossings have a
    kind OpenStreetMap gives (bridge, tunnel, culvert, ford or level crossing); and the bytes the points would add
    to the pack."""
    by_pair: dict[str, dict] = defaultdict(lambda: {"points": 0, "by_kind": defaultdict(int),
                                                     "by_relation": defaultdict(int)})
    by_kind: dict[str, int] = defaultdict(int)
    by_relation: dict[str, int] = defaultdict(int)
    for c in found:
        k = c["kind"] or "not given"
        p = by_pair[pair_name(layer_of[c["a"]], layer_of[c["b"]])]
        p["points"] += 1
        p["by_kind"][k] += 1
        p["by_relation"][c["relation"]] += 1
        by_kind[k] += 1
        by_relation[c["relation"]] += 1
    pairs = {}
    for name in sorted(by_pair):
        p = by_pair[name]
        crossing = p["by_relation"].get("crosses", 0)
        marked = sum(v for k, v in p["by_kind"].items() if k in CROSSING_KINDS)
        pairs[name] = {"points": p["points"], "by_kind": dict(sorted(p["by_kind"].items())),
                       "by_relation": dict(sorted(p["by_relation"].items())),
                       "crossings_with_kind_given": marked, "crossings": crossing,
                       "share_given": round(marked / crossing, 3) if crossing else None}
    return {"points": len(found), "by_kind": dict(sorted(by_kind.items())),
            "by_relation": dict(sorted(by_relation.items())), "by_pair": pairs,
            "sections_and_nodes_read": dict(sorted(tags_read.items())),
            "pack_bytes": pack_bytes(found)}


def pack_bytes(found: list[dict]) -> dict:
    """What the points would add to the pack: POINT_BYTES each, and that compressed, as the pack's records are."""
    if not found:
        return {"plain": 0, "compressed": 0}
    ids = {}
    for c in found:
        ids.setdefault(c["a"], len(ids))
        ids.setdefault(c["b"], len(ids))
    kind_no = {k: i for i, k in enumerate(("",) + KINDS)}
    rel_no = {k: i for i, k in enumerate(RELATIONS)}
    rows = np.zeros(len(found), dtype=[("a", "<u4"), ("b", "<u4"), ("lon", "<i4"), ("lat", "<i4"), ("kind", "u1"),
                                      ("rel", "u1")])
    for i, c in enumerate(found):
        by = 0 if c["by"] is None else (1 if c["by"] == c["a"] else 2)
        rows[i] = (ids[c["a"]], ids[c["b"]], round(c["at"][0] * 1e7), round(c["at"][1] * 1e7), kind_no[c["kind"]],
                   rel_no[c["relation"]] * 4 + by)
    raw = rows.tobytes()
    return {"plain": len(raw), "compressed": len(zlib.compress(raw, 6))}


# The stage ------------------------------------------------------------------------------------------------------

def line_layers(ctx) -> list[str]:
    asked = ctx.settings.get("layers")
    if asked:
        return list(asked)
    return [k for k, v in ctx.pack.layers.items() if v.geometry == "line"]


def run(ctx) -> None:
    s = ctx.settings
    meet_m = float(s.get("meet_m", MEET_M))
    near_m = float(s.get("near_m", NEAR_M))
    merge_m = float(s.get("merge_m", MERGE_M))
    twin_m = float(s.get("twin_m", TWIN_M))
    layers = line_layers(ctx)
    ctx.progress.line("Reading the bridges, tunnels, culverts, fords and level crossings within the coverage.")
    out = osm_source.run_reading(ctx, "line_crossings", {})
    t_r, t_g = osm_source.load_boxes(out)
    tags_read: dict[str, int] = defaultdict(int)
    for r in t_r:
        tags_read[r["tag"]] += 1
    ctx.progress.line(f"Read {len(t_r):,} sections and nodes: "
                      + ", ".join(f"{v:,} {k}" for k, v in sorted(tags_read.items())) + ".")

    recs, geoms = features.load_layers(Path(ctx.previous), set(layers))
    ctx.progress.line(f"Finding where the {len(recs):,} lines of the layers {', '.join(layers)} cross or join.")
    ways_of: dict[str, list[int]] = {}
    for kind in ("osm-waterways", "osm-streets"):
        folder = ctx.earlier.get(kind)
        if folder is not None and (Path(folder) / "ways.json").is_file():
            ways_of.update(json.loads((Path(folder) / "ways.json").read_text(encoding="utf-8"))["ways"])
    found = find_crossings(recs, geoms, ways_of, t_r, t_g, meet_m, near_m, merge_m, twin_m)
    layer_of = {r["id"]: r["layer"] for r in recs}
    del geoms, t_g

    for name in ("features.json", "shapes.wkb"):
        features.keep_file(Path(ctx.previous) / name, ctx.claim(Path(ctx.folder) / name))
    ctx.claim(Path(ctx.folder) / CROSSINGS).write_text(
        json.dumps({"about": "Where two lines cross or join (P4-T17be): each a, b (feature identifiers), at "
                             "(longitude, latitude), kind, relation and by. The writing stage stores the "
                             "crossings in the pack (P4-T17au).", "crossings": found}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8", newline="\n")
    c = counts(found, layer_of, tags_read)
    ctx.claim(Path(ctx.folder) / REPORT).write_text(
        json.dumps({"counts": c}, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8", newline="\n")
    ctx.progress.line(f"{c['points']:,} points where two lines cross or join: "
                      + ", ".join(f"{v:,} {k}" for k, v in c["by_relation"].items()) + ".")
    ctx.progress.line("By kind: " + ", ".join(f"{v:,} {k}" for k, v in c["by_kind"].items()) + ".")
    ctx.progress.line(f"In the pack they would take {c['pack_bytes']['plain']:,} bytes, "
                      f"{c['pack_bytes']['compressed']:,} compressed. The counts are in {REPORT}, the points in "
                      f"{CROSSINGS}.")
