"""Stage "network": the roads and paths as a network of junctions and links, from OpenStreetMap's own shared points
(P5-T1c, design docs/plan/p5-t1-design.md sections 2.1, 3 and 4; NAV-5, NAV-6, DMT-1).

The streets and paths layers are joined by name and simplified to 2 metres, which loses where roads really meet. This
stage reads the ways again from the planet file, unsimplified, one reading box at a time (osm_source.run_reading), and
builds the network from the points they share:

* A point is known by its position in whole ten-millionths of a degree, as GeoDesk keeps no numbers for untagged
  points but gives every way that uses a point exactly the same coordinates for it (design 3.1).
* Each point of each way is counted, 1 where it is a way's end and 2 where it is in a way's middle (a way that ends
  where it starts counts its first point twice as an end). A point counted 1 is a dead end, 2 a bend or two ways
  joining end to end, and 3 or more a junction (design 4.1).
* The ways are cut at every junction and dead end. Pieces that meet end to end at a point counted 2 are joined into
  one link when they have the same name, number, kind, class, roundabout and one-way, so a road that OpenStreetMap
  splits at a bridge or a speed limit is one link. Where they differ, the point is a name change point: stored like a
  junction with two links, passed through in travel (design 4.2).
* A loop is a link whose two ends are one junction. A ring with no junction on it is given a name change point at its
  most northerly point, so it has an end.

Each link stores its name (English where given, else local), number, kind (its highway value, a _link way its road's),
class (road, service or path, by mapdata/config/network.yaml), length in metres on the WGS 84 ellipsoid from the
unsimplified points, one-way flags, its shape simplified to 2 metres with both ends exact, the junctions at its ends,
its leaving and arriving bearings over the last 15 metres of the real road, its OpenStreetMap ways, and the feature
it belongs to (design 3.3). Each junction lists its links in clockwise order of their bearings leaving it (design 4.4).

The stage writes, beside the features of the stage before (kept unchanged):

* network-roads.json and network-roads.bin: the network, as a head (counts, word lists, names and features used,
  and the columns' names, types and lengths) and the columns one after another, little-endian (save_columns). The
  writing stage stores it in the pack from P5-T1i.
* network-points.json: the tagged points read for stop points and junctions of their own (P5-T1d, P5-T1e).
* network.json: the counts for the quality report, and the dead ends within 3 metres of another link, which may be
  roads drawn to stop short without sharing a point (design 3.1, 5.7).
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import shapely
import yaml

from mapdata.pipeline import features
from mapdata.stages import osm_source

CONFIG = Path(__file__).resolve().parents[1] / "config" / "network.yaml"
REPORT = "network.json"
POINTS = "network-points.json"
SCALE = 10_000_000             # whole ten-millionths of a degree, as compact coordinates
METRES_PER_DEGREE = 111_320.0
# The junction kinds, in the order their numbers are stored (design 6.2). This stage makes the first three; the
# others come with P5-T1d to P5-T1j.
JUNCTION_KINDS = ("junction", "dead end", "name change point", "edge point", "roundabout", "mini roundabout",
                  "merged", "confluence", "mouth", "tripoint")
JUNCTION, DEAD_END, NAME_CHANGE = 0, 1, 2
CLASSES = ("road", "service", "path")
# Each link's flags (design 6.2).
ONE_WAY_FORWARDS, ONE_WAY_BACKWARDS, ROUNDABOUT, FLOWS, OFF_COVERAGE = 1, 2, 4, 8, 16
FLAG_WORDS = {"one way forwards": ONE_WAY_FORWARDS, "one way backwards": ONE_WAY_BACKWARDS,
              "part of a roundabout": ROUNDABOUT, "flows": FLOWS, "runs off the coverage": OFF_COVERAGE}
# WGS 84
_A = 6_378_137.0
_E2 = 6.694379990141317e-3


def load_settings(path: Path = CONFIG) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def fingerprint_extra(stage: dict) -> dict:
    """The tags and measures are in network.yaml, so changing it makes the stage run again."""
    return {"network": load_settings()}


# The tags -------------------------------------------------------------------------------------------------------

def roads_query(roads: dict) -> str:
    """The query for the roads and paths, from the classes and the ways left out."""
    left = roads.get("left_out") or {}
    plain = [k for kinds in roads["classes"].values() for k in kinds if k not in left]
    parts = [f"w[highway={','.join(plain)}]"]
    for k, values in left.items():
        parts.append(f"w[highway={k}][{k}!={','.join(values)}]")
    return ", ".join(parts)


def classify(tags: dict, roads: dict) -> tuple[str, str] | None:
    """The kind and class of a way with these tags, or None for one the network leaves out. A _link way has its
    road's kind: highway=primary_link is "primary"."""
    highway = tags.get("highway") or ""
    cls = next((c for c, kinds in roads["classes"].items() if highway in kinds), None)
    if cls is None:
        return None
    if (tags.get(highway) or "") in (roads.get("left_out") or {}).get(highway, ()):
        return None
    return highway.removesuffix("_link"), cls


def one_way(tags: dict, kind: str, roads: dict) -> int:
    """1 where the way is one way in the direction it is drawn, -1 against it, 0 both ways."""
    value = (tags.get("oneway") or "").strip().lower()
    if value in ("yes", "true", "1"):
        return 1
    if value in ("-1", "reverse"):
        return -1
    if value == "no":
        return 0
    if (tags.get("junction") or "") in roads.get("roundabout", ()):
        return 1
    return 1 if kind in roads.get("one_way_kinds", ()) else 0


def name_of(tags: dict) -> str:
    return ((tags.get("name:en") or "").strip() or (tags.get("name") or "").strip())


# Reading --------------------------------------------------------------------------------------------------------

def read(source, cfg: dict, box=None, seen: set | None = None):
    """Each way of the network and each tagged point in the box (or everywhere), as (record, shape): a way's record
    has net "roads", its kind and class and the tags kept; a point's has net "points" and its tags kept."""
    roads = cfg["roads"]
    query = roads_query(roads) + ", " + cfg["points_query"]
    for o in source.query(query, box, seen):
        g = o.shape
        if g is None or g.is_empty:
            continue
        if o.kind == "way":
            found = classify(o.tags, roads)
            if found is None or g.geom_type != "LineString":
                continue
            r = {"id": o.id, "net": "roads", "kind": found[0], "class": found[1]}
            r.update({k: o.tags[k] for k in cfg["way_tags"] if o.tags.get(k)})
        elif o.kind == "node":
            r = {"id": o.id, "net": "points"}
            r.update({k: o.tags[k] for k in cfg["point_tags"] if o.tags.get(k)})
        else:
            continue   # a pedestrian area is not a line
        yield r, g


def read_job(source, request: dict, out: Path) -> None:
    """The ways of the network, unsimplified, and its tagged points, one reading box at a time."""
    cfg = request["network"]
    seen: set[str] = set()
    boxes = request["reading_boxes"]
    for n, box in enumerate(boxes):
        recs, geoms = [], []
        for r, g in read(source, cfg, box, seen):
            recs.append(r)
            geoms.append(g)
        ways = sum(1 for r in recs if r["net"] == "roads")
        points = len(recs) - ways
        osm_source.save_box(request, out, n, recs, geoms)
        source.say(f"Reading box {n + 1} of {len(boxes)}: {ways:,} roads, streets and paths, and {points:,} "
                   "tagged points.")


# The ways as columns --------------------------------------------------------------------------------------------

@dataclass
class Ways:
    """Ways as columns: each way's OpenStreetMap number and tags, and all their points, in whole ten-millionths of a
    degree, with each way's first point at offsets[i] and its last at offsets[i + 1] - 1."""
    ids: np.ndarray        # int64
    tags: list[dict]
    offsets: np.ndarray    # intp, one more than the ways
    x: np.ndarray          # int64
    y: np.ndarray          # int64


def ways_from(records: list[dict], geoms: list) -> Ways:
    """The ways in order of their numbers, each with its points as whole ten-millionths of a degree."""
    order = sorted(range(len(records)), key=lambda i: int(str(records[i]["id"]).rpartition("w")[2]))
    ids = np.array([int(str(records[i]["id"]).rpartition("w")[2]) for i in order], dtype=np.int64)
    if not order:
        e = np.zeros(0, dtype=np.int64)
        return Ways(ids, [], np.zeros(1, dtype=np.intp), e, e)
    coords, which = shapely.get_coordinates(np.array([geoms[i] for i in order], dtype=object), return_index=True)
    counts = np.bincount(which, minlength=len(order))
    offsets = np.zeros(len(order) + 1, dtype=np.intp)
    np.cumsum(counts, out=offsets[1:])
    return Ways(ids, [records[i] for i in order], offsets, np.rint(coords[:, 0] * SCALE).astype(np.int64),
                np.rint(coords[:, 1] * SCALE).astype(np.int64))


def point_key(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """A point's identifier, its position packed into one 64-bit number (design 3.1)."""
    return ((y.astype(np.int64) + 900_000_000) << 32) | (x.astype(np.int64) + 1_800_000_000)


# Measuring ------------------------------------------------------------------------------------------------------

def _step_metres(x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Metres east and north from each point to the next, on the WGS 84 ellipsoid, with the radii of curvature at the
    middle of each step: true to well under a millimetre over a road's short steps."""
    lon = np.radians(x / SCALE)
    lat = np.radians(y / SCALE)
    mid = (lat[1:] + lat[:-1]) / 2
    s2 = np.sin(mid) ** 2
    w = np.sqrt(1 - _E2 * s2)
    north_r = _A * (1 - _E2) / w ** 3
    east_r = _A / w * np.cos(mid)
    return (lon[1:] - lon[:-1]) * east_r, (lat[1:] - lat[:-1]) * north_r


def _bearing(dx: np.ndarray, dy: np.ndarray) -> np.ndarray:
    return np.degrees(np.arctan2(dx, dy)) % 360


# Building the network -------------------------------------------------------------------------------------------

@dataclass
class Network:
    """One network type's junctions and links, as columns (design 4.3, 6.2). Links are numbered from 1, so the sign
    of a number in a junction's list can say which end of the link is there; junctions are numbered from 1 too, in
    order of their point's identifier (south to north, then west to east along a row)."""
    junction_x: np.ndarray       # int32, ten-millionths of a degree
    junction_y: np.ndarray       # int32
    junction_kind: np.ndarray    # uint8, an index into JUNCTION_KINDS
    junction_count: np.ndarray   # int32, how many link ends each junction has
    junction_links: np.ndarray   # int32, each junction's link numbers in clockwise order: + starts here, - ends here
    link_start: np.ndarray       # int32, junction numbers
    link_end: np.ndarray         # int32
    link_name: np.ndarray        # int32, an index into names, -1 for none
    link_ref: np.ndarray         # int32, an index into names, -1 for none
    link_kind: np.ndarray        # uint8, an index into kinds
    link_class: np.ndarray       # uint8, an index into CLASSES
    link_flags: np.ndarray       # uint8, FLAG_WORDS
    link_feature: np.ndarray     # int32, an index into feature_ids, -1 for none
    link_length_dm: np.ndarray   # uint32, decimetres
    link_leave: np.ndarray       # uint16, tenths of a degree, from the start towards bearing_m along
    link_arrive: np.ndarray      # uint16, tenths of a degree, from bearing_m before the end to the end
    shape_count: np.ndarray      # int32, points of each link's simplified shape
    shape_x: np.ndarray          # int32
    shape_y: np.ndarray          # int32
    way_count: np.ndarray        # int32, OpenStreetMap ways of each link
    way_ids: np.ndarray          # int64
    names: list[str] = field(default_factory=list)
    kinds: list[str] = field(default_factory=list)
    feature_ids: list[str] = field(default_factory=list)
    rings: int = 0               # rings with no junction, given a name change point

    @property
    def links(self) -> int:
        return len(self.link_start)

    @property
    def junctions(self) -> int:
        return len(self.junction_x)

    def offsets(self, counts: np.ndarray) -> np.ndarray:
        out = np.zeros(len(counts) + 1, dtype=np.intp)
        np.cumsum(counts.astype(np.intp), out=out[1:])
        return out

    def links_at(self, junction: int) -> list[int]:
        """The signed link numbers at a junction (numbered from 1), in clockwise order."""
        off = self.offsets(self.junction_count)
        return self.junction_links[off[junction - 1]:off[junction]].tolist()

    def shape(self, link: int) -> np.ndarray:
        """A link's simplified shape (numbered from 1), as degrees, longitude then latitude."""
        off = self.offsets(self.shape_count)
        a, b = off[link - 1], off[link]
        return np.stack([self.shape_x[a:b], self.shape_y[a:b]], axis=1) / SCALE

    def ways_of(self, link: int) -> list[int]:
        off = self.offsets(self.way_count)
        return self.way_ids[off[link - 1]:off[link]].tolist()

    def columns(self) -> dict[str, np.ndarray]:
        return {k: getattr(self, k) for k in COLUMNS}


COLUMNS = ("junction_x", "junction_y", "junction_kind", "junction_count", "junction_links", "link_start", "link_end",
           "link_name", "link_ref", "link_kind", "link_class", "link_flags", "link_feature", "link_length_dm",
           "link_leave", "link_arrive", "shape_count", "shape_x", "shape_y", "way_count", "way_ids")


def _chains(n_seg: int, joined: dict) -> list[tuple[list[tuple[int, bool]], bool]]:
    """The segments joined into chains: each a list of (segment, reversed) in order, and whether it is a ring. A
    segment's side 0 is its start and side 1 its end; joined maps (segment, side) to the (segment, side) it is
    joined to. A chain that is not a ring runs so its lowest segment goes forwards."""
    seen = np.zeros(n_seg, dtype=bool)
    out = []
    for s in range(n_seg):
        if seen[s]:
            continue
        seg, side, ring = s, 0, False
        while (seg, side) in joined:          # back to the chain's free end, or round to where it began
            t, ts = joined[(seg, side)]
            seg, side = t, 1 - ts
            if seg == s and side == 0:
                ring = True
                break
        seg, enter = (s, 0) if ring else (seg, side)
        seq = []
        while True:
            seq.append((seg, enter == 1))
            seen[seg] = True
            nxt = joined.get((seg, 1 - enter))
            if nxt is None:
                break
            seg, enter = nxt
            if ring and seg == s:
                break
        if not ring and min(seq)[1]:
            seq = [(g, not r) for g, r in reversed(seq)]
        out.append((seq, ring))
    return out


def build_network(ways: Ways, roads: dict, settings: dict, way_feature: dict[int, str] | None = None) -> Network:
    """The network of these ways (design 4): junctions, links and name change points, each link's attributes and
    bearings, and each junction's links in clockwise order. way_feature gives the feature of each way number, where
    known."""
    way_feature = way_feature or {}
    bearing_m = float(settings.get("bearing_m", 15))
    tol_m = float(settings.get("tolerance_m", 2))

    # Each way's attributes, and the key that must match for two of its pieces to be one link.
    n_way = len(ways.ids)
    kind_s, cls_s, name_s, ref_s, ow, ring_f = [], [], [], [], [], []
    for t in ways.tags:
        kind_s.append(t["kind"])
        cls_s.append(t["class"])
        name_s.append(name_of(t))
        ref_s.append((t.get("ref") or "").strip())
        ow.append(one_way(t, t["kind"], roads))
        ring_f.append((t.get("junction") or "") in roads.get("roundabout", ()))
    codes: dict[tuple, int] = {}
    key = np.array([codes.setdefault((name_s[i], ref_s[i], kind_s[i], cls_s[i], ring_f[i]), len(codes))
                    for i in range(n_way)], dtype=np.int64)
    oneway = np.array(ow, dtype=np.int8)

    # The points, with repeated points of a way dropped, and ways of fewer than two points left out.
    way_of = np.repeat(np.arange(n_way, dtype=np.intp), np.diff(ways.offsets))
    x, y = ways.x, ways.y
    dup = np.zeros(len(x), dtype=bool)
    if len(x):
        dup[1:] = (x[1:] == x[:-1]) & (y[1:] == y[:-1]) & (way_of[1:] == way_of[:-1])
    x, y, way_of = x[~dup], y[~dup], way_of[~dup]
    counts = np.bincount(way_of, minlength=n_way)
    live = counts >= 2
    pts = live[way_of]
    x, y, way_of = x[pts], y[pts], way_of[pts]
    counts = counts * live
    offsets = np.zeros(n_way + 1, dtype=np.intp)
    np.cumsum(counts, out=offsets[1:])
    firsts, lasts = offsets[:-1][live], offsets[1:][live] - 1

    # Each point counted, 1 at a way's end and 2 in its middle (design 4.1).
    is_end = np.zeros(len(x), dtype=bool)
    is_end[firsts] = True
    is_end[lasts] = True
    keys = point_key(x, y)
    uniq, uid = np.unique(keys, return_inverse=True)
    uid = uid.astype(np.intp).reshape(-1)
    weight = np.bincount(uid, weights=np.where(is_end, 1, 2), minlength=len(uniq)).astype(np.int64)

    # The ways cut at every way end, dead end and junction, into segments.
    cut = np.flatnonzero(is_end | (weight[uid] != 2))
    a, b = cut[:-1], cut[1:]
    inside = way_of[a] == way_of[b]   # a way's first and last points are cuts, so a pair across two ways is not
    sa, sb = a[inside], b[inside]
    seg_way = way_of[sa]
    n_seg = len(sa)

    # Segments joined end to end at a point counted 2, when they are of one road (design 4.2).
    inc_uid = np.concatenate([uid[sa], uid[sb]])
    inc_seg = np.concatenate([np.arange(n_seg), np.arange(n_seg)])
    inc_side = np.concatenate([np.zeros(n_seg, dtype=np.int8), np.ones(n_seg, dtype=np.int8)])
    ends_at = np.bincount(inc_uid, minlength=len(uniq))
    two = np.flatnonzero((weight[inc_uid] == 2) & (ends_at[inc_uid] == 2))
    two = two[np.argsort(inc_uid[two], kind="stable")]
    pa, pb = two[0::2], two[1::2]
    ga, da, gb, db = inc_seg[pa], inc_side[pa], inc_seg[pb], inc_side[pb]
    wa, wb = seg_way[ga], seg_way[gb]
    same_dir = da != db
    ok = (key[wa] == key[wb]) & np.where(same_dir, oneway[wa] == oneway[wb], oneway[wa] == -oneway[wb])
    joined: dict = {}
    for i in np.flatnonzero(ok).tolist():
        joined[(int(ga[i]), int(da[i]))] = (int(gb[i]), int(db[i]))
        joined[(int(gb[i]), int(db[i]))] = (int(ga[i]), int(da[i]))
    chains = _chains(n_seg, joined)

    # Each chain's points, in order: a segment's first point is left out after the first, as it is the last
    # segment's last.
    S = np.array([g for seq, _r in chains for g, _rev in seq], dtype=np.intp)
    R = np.array([rev for seq, _r in chains for _g, rev in seq], dtype=bool)
    F = np.array([k == 0 for seq, _r in chains for k in range(len(seq))], dtype=bool)
    C = np.repeat(np.arange(len(chains), dtype=np.intp), [len(seq) for seq, _r in chains])
    skip = (~F).astype(np.intp)
    cnt = sb[S] - sa[S] + 1 - skip
    base = np.repeat(np.cumsum(cnt) - cnt, cnt)
    off = np.arange(int(cnt.sum()), dtype=np.intp) - base
    idx = np.where(np.repeat(R, cnt), np.repeat(sb[S] - skip, cnt) - off, np.repeat(sa[S] + skip, cnt) + off)
    link_pts = np.bincount(C, weights=cnt, minlength=len(chains)).astype(np.intp)
    lx, ly, luid = x[idx], y[idx], uid[idx]

    # A ring with no junction starts and ends at its most northerly point, a name change point.
    rings = [k for k, (_seq, r) in enumerate(chains) if r]   # joined only at points counted 2, so no junction
    if rings:
        lo = _offsets(link_pts)
        for k in rings:
            s, e = lo[k], lo[k + 1]
            px, py, pu = lx[s:e - 1], ly[s:e - 1], luid[s:e - 1]
            top = int(np.lexsort((px, -py))[0])
            lx[s:e] = np.append(np.roll(px, -top), px[top])
            ly[s:e] = np.append(np.roll(py, -top), py[top])
            luid[s:e] = np.append(np.roll(pu, -top), pu[top])
    lo = _offsets(link_pts)
    start_uid, end_uid = luid[lo[:-1]], luid[lo[1:] - 1]

    # Junctions: every link end, numbered from 1 in order of position.
    ends = np.unique(np.concatenate([start_uid, end_uid]))
    number = np.zeros(len(uniq), dtype=np.int64)
    number[ends] = np.arange(1, len(ends) + 1)
    w = weight[ends]
    jkind = np.where(w == 1, DEAD_END, np.where(w == 2, NAME_CHANGE, JUNCTION)).astype(np.uint8)
    ju = uniq[ends]
    jy = ((ju >> 32) - 900_000_000).astype(np.int32)
    jx = ((ju & 0xFFFFFFFF) - 1_800_000_000).astype(np.int32)

    # Lengths and bearings, from the unsimplified points.
    dx, dy = _step_metres(lx, ly)
    step = np.hypot(dx, dy)
    same_link = np.ones(len(lx) - 1, dtype=bool) if len(lx) else np.zeros(0, dtype=bool)
    same_link[lo[1:-1] - 1] = False
    step = np.where(same_link, step, 0.0)
    along = np.zeros(len(lx))
    np.cumsum(step, out=along[1:])
    first_at, last_at = along[lo[:-1]], along[lo[1:] - 1]
    length = last_at - first_at
    reach = np.minimum(bearing_m, length)
    leave_pt = _point_at(along, lx, ly, first_at + reach, lo)
    arrive_pt = _point_at(along, lx, ly, last_at - reach, lo)
    sx, sy = lx[lo[:-1]], ly[lo[:-1]]
    ex, ey = lx[lo[1:] - 1], ly[lo[1:] - 1]
    leave = _bearing_between(sx, sy, *leave_pt)
    arrive = _bearing_between(*arrive_pt, ex, ey)

    # Each link's words and flags, from its first segment's way; its ways and its feature.
    names: dict[str, int] = {}
    kinds: dict[str, int] = {}
    features_used: dict[str, int] = {}
    n_link = len(chains)
    l_name = np.full(n_link, -1, dtype=np.int32)
    l_ref = np.full(n_link, -1, dtype=np.int32)
    l_kind = np.zeros(n_link, dtype=np.uint8)
    l_class = np.zeros(n_link, dtype=np.uint8)
    l_flags = np.zeros(n_link, dtype=np.uint8)
    l_feature = np.full(n_link, -1, dtype=np.int32)
    way_lists: list[list[int]] = []
    for k, (seq, _ring) in enumerate(chains):
        g0, r0 = seq[0]
        wi = int(seg_way[g0])
        if name_s[wi]:
            l_name[k] = names.setdefault(name_s[wi], len(names))
        if ref_s[wi]:
            l_ref[k] = names.setdefault(ref_s[wi], len(names))
        l_kind[k] = kinds.setdefault(kind_s[wi], len(kinds))
        l_class[k] = CLASSES.index(cls_s[wi])
        o = int(oneway[wi]) * (-1 if r0 else 1)
        l_flags[k] = (ONE_WAY_FORWARDS if o > 0 else ONE_WAY_BACKWARDS if o < 0 else 0) | \
                     (ROUNDABOUT if ring_f[wi] else 0)
        wids = list(dict.fromkeys(int(ways.ids[seg_way[g]]) for g, _r in seq))
        way_lists.append(wids)
        fid = next((way_feature[w] for w in wids if w in way_feature), None)
        if fid is not None:
            l_feature[k] = features_used.setdefault(fid, len(features_used))

    # The shapes, simplified to tol_m with both ends exact.
    shape_count, shape_x, shape_y = _simplify(lx, ly, link_pts, tol_m)

    # Each junction's links in clockwise order of their bearing leaving it (design 4.4).
    nums = np.arange(1, n_link + 1, dtype=np.int64)
    at = np.concatenate([number[start_uid], number[end_uid]])
    signed = np.concatenate([nums, -nums])
    out_b = np.concatenate([np.round(leave * 10) % 3600, np.round((arrive + 180) % 360 * 10) % 3600])
    order = np.lexsort((np.abs(signed), signed < 0, out_b, at))
    j_links = signed[order].astype(np.int32)
    j_count = np.bincount(at - 1, minlength=len(ends)).astype(np.int32)

    return Network(
        junction_x=jx, junction_y=jy, junction_kind=jkind, junction_count=j_count, junction_links=j_links,
        link_start=number[start_uid].astype(np.int32), link_end=number[end_uid].astype(np.int32),
        link_name=l_name, link_ref=l_ref, link_kind=l_kind, link_class=l_class, link_flags=l_flags,
        link_feature=l_feature, link_length_dm=np.round(length * 10).astype(np.uint32),
        link_leave=(np.round(leave * 10) % 3600).astype(np.uint16),
        link_arrive=(np.round(arrive * 10) % 3600).astype(np.uint16),
        shape_count=shape_count, shape_x=shape_x, shape_y=shape_y,
        way_count=np.array([len(w) for w in way_lists], dtype=np.int32),
        way_ids=np.array([w for ws in way_lists for w in ws], dtype=np.int64),
        names=list(names), kinds=list(kinds), feature_ids=list(features_used), rings=len(rings))


def _offsets(counts: np.ndarray) -> np.ndarray:
    out = np.zeros(len(counts) + 1, dtype=np.intp)
    np.cumsum(counts, out=out[1:])
    return out



def _point_at(along: np.ndarray, x: np.ndarray, y: np.ndarray, target: np.ndarray, lo: np.ndarray):
    """The point at each target distance along its own link (target is in the running total along), interpolated
    between the points either side."""
    j = np.searchsorted(along, target, side="left")
    j = np.clip(j, lo[:-1] + 1, lo[1:] - 1)
    i = j - 1
    span = along[j] - along[i]
    f = np.where(span > 0, (target - along[i]) / np.where(span > 0, span, 1), 0.0)
    f = np.clip(f, 0.0, 1.0)
    return x[i] + (x[j] - x[i]) * f, y[i] + (y[j] - y[i]) * f


def _bearing_between(x1, y1, x2, y2) -> np.ndarray:
    lat = np.radians((np.asarray(y1) + np.asarray(y2)) / 2 / SCALE)
    s2 = np.sin(lat) ** 2
    w = np.sqrt(1 - _E2 * s2)
    dx = np.radians((np.asarray(x2) - np.asarray(x1)) / SCALE) * _A / w * np.cos(lat)
    dy = np.radians((np.asarray(y2) - np.asarray(y1)) / SCALE) * _A * (1 - _E2) / w ** 3
    return _bearing(dx, dy)


def _simplify(x: np.ndarray, y: np.ndarray, counts: np.ndarray, tol_m: float):
    """Each link's line simplified to tol_m, in metres east and north (each longitude scaled at its own latitude),
    keeping both ends exactly. A loop that would shrink to nothing keeps its points."""
    n = len(counts)
    if not n:
        z = np.zeros(0, dtype=np.int32)
        return z, z, z
    c = np.cos(np.radians(y / SCALE))
    fx = x * c / SCALE * METRES_PER_DEGREE
    fy = y / SCALE * METRES_PER_DEGREE
    which = np.repeat(np.arange(n, dtype=np.intp), counts)
    lines = shapely.linestrings(np.stack([fx, fy], axis=1), indices=which)
    simple = shapely.simplify(lines, tol_m, preserve_topology=False)
    bad = shapely.is_empty(simple) | (shapely.length(simple) <= 0)
    simple = np.where(bad, lines, simple)
    coords, back = shapely.get_coordinates(simple, return_index=True)
    sy = coords[:, 1] / METRES_PER_DEGREE * SCALE
    sx = coords[:, 0] / METRES_PER_DEGREE * SCALE / np.cos(np.radians(sy / SCALE))
    return (np.bincount(back, minlength=n).astype(np.int32), np.rint(sx).astype(np.int32),
            np.rint(sy).astype(np.int32))


# Features of links with no way numbers --------------------------------------------------------------------------

def features_by_nearness(net: Network, records: list[dict], geoms: list, within_m: float) -> int:
    """Each link with no feature takes the feature of records (layers whose features keep no way numbers) with its
    name or number whose line lies within within_m of the link's middle (design 3.3). Returns how many did."""
    missing = np.flatnonzero(net.link_feature < 0)
    if not len(missing) or not records:
        return 0
    words = {i: w for i, w in enumerate(net.names)}
    lines = [shapely.LineString(net.shape(int(k) + 1)) for k in missing]
    mids = shapely.line_interpolate_point(np.array(lines, dtype=object), 0.5, normalized=True)
    tree = shapely.STRtree(np.array(geoms, dtype=object))
    near_deg = within_m / METRES_PER_DEGREE
    found = 0
    used = {f: i for i, f in enumerate(net.feature_ids)}
    for k, mid in zip(missing.tolist(), mids.tolist()):
        mine = {words.get(int(net.link_name[k])), words.get(int(net.link_ref[k]))} - {None}
        if not mine:
            continue
        lat = math.cos(math.radians(mid.y))
        best = None
        for j in tree.query(mid, predicate="dwithin", distance=near_deg / max(lat, 0.01)).tolist():
            r = records[j]
            theirs = {r.get("name"), r.get("ref"), *(str(r.get("name") or "").split(", ")[:1])} - {None, ""}
            if not mine & theirs:
                continue
            d = _metres_between(mid, geoms[j])
            if d <= within_m and (best is None or (d, r["id"]) < best):
                best = (d, r["id"])
        if best is not None:
            net.link_feature[k] = used.setdefault(best[1], len(used))
            found += 1
    net.feature_ids = list(used)
    return found


def _metres_between(point, geom) -> float:
    c = math.cos(math.radians(point.y))
    near = shapely.shortest_line(point, geom).coords
    (x1, y1), (x2, y2) = near[0], near[-1]
    return math.hypot((x2 - x1) * c, y2 - y1) * METRES_PER_DEGREE


# Checks for the report ------------------------------------------------------------------------------------------

def dead_ends_near_a_link(net: Network, within_m: float) -> list[dict]:
    """The dead ends within within_m of a link that does not end there: a road drawn to stop short of another road
    without sharing its point, or a real gap such as a bollard. They are listed, not joined (design 3.1)."""
    dead = np.flatnonzero(net.junction_kind == DEAD_END)
    if not len(dead) or not net.links:
        return []
    c = np.cos(np.radians(net.shape_y / SCALE))
    xy = np.stack([net.shape_x * c, net.shape_y], axis=1) / SCALE * METRES_PER_DEGREE
    which = np.repeat(np.arange(net.links, dtype=np.intp), net.shape_count)
    lines = shapely.linestrings(xy, indices=which)
    jc = np.cos(np.radians(net.junction_y[dead] / SCALE))
    pts = shapely.points(np.stack([net.junction_x[dead] * jc, net.junction_y[dead]], axis=1) / SCALE
                         * METRES_PER_DEGREE)
    left, right = shapely.STRtree(lines).query(pts, predicate="dwithin", distance=within_m)
    out = []
    seen = set()
    for p, ln in zip(left.tolist(), right.tolist()):
        j = int(dead[p]) + 1
        if j in seen or net.link_start[ln] == j or net.link_end[ln] == j:
            continue
        seen.add(j)
        mine = [abs(s) for s in net.links_at(j)]
        out.append({"at": [int(net.junction_x[j - 1]) / SCALE, int(net.junction_y[j - 1]) / SCALE],
                    "name": _link_words(net, mine[0]), "near": _link_words(net, ln + 1),
                    "metres": round(float(shapely.distance(pts[p], lines[ln])), 1)})
    return out


def _link_words(net: Network, link: int) -> str:
    k = link - 1
    name = net.names[net.link_name[k]] if net.link_name[k] >= 0 else ""
    ref = net.names[net.link_ref[k]] if net.link_ref[k] >= 0 else ""
    return ", ".join(v for v in (ref, name) if v) or net.kinds[net.link_kind[k]]


def counts(net: Network) -> dict:
    km = defaultdict(float)
    links = defaultdict(int)
    for c, length in zip(net.link_class.tolist(), net.link_length_dm.tolist()):
        km[CLASSES[c]] += length / 10_000
        links[CLASSES[c]] += 1
    kinds = defaultdict(int)
    for k in net.junction_kind.tolist():
        kinds[JUNCTION_KINDS[k]] += 1
    flags = {w: int(np.count_nonzero(net.link_flags & bit)) for w, bit in FLAG_WORDS.items()}
    loops = int(np.count_nonzero(net.link_start == net.link_end))
    return {"junctions": net.junctions, "links": net.links, "junctions_by_kind": dict(sorted(kinds.items())),
            "links_by_class": dict(links), "km_by_class": {k: round(v, 1) for k, v in km.items()},
            "links_by_flag": flags, "loops": loops, "rings_with_no_junction": net.rings,
            "links_with_a_feature": int(np.count_nonzero(net.link_feature >= 0)), "ways": int(len(net.way_ids))}


# Saving ---------------------------------------------------------------------------------------------------------

def save_columns(folder: Path, name: str, head: dict, columns: dict[str, np.ndarray], claim=lambda p: p) -> None:
    """A head as JSON (name.json, with each column's name, type and length added) and the columns one after another,
    little-endian (name.bin). The same columns always give the same bytes."""
    listed = []
    with open(claim(Path(folder) / f"{name}.bin"), "wb") as out:
        for key, arr in columns.items():
            arr = np.ascontiguousarray(arr)
            dt = arr.dtype.newbyteorder("<") if arr.dtype.itemsize > 1 else arr.dtype
            out.write(arr.astype(dt, copy=False).tobytes())
            listed.append([key, dt.str, int(arr.size)])
    text = json.dumps({**head, "columns": listed}, ensure_ascii=False, sort_keys=True, indent=1)
    claim(Path(folder) / f"{name}.json").write_text(text, encoding="utf-8", newline="\n")


def load_columns(folder: Path, name: str) -> tuple[dict, dict[str, np.ndarray]]:
    head = json.loads((Path(folder) / f"{name}.json").read_text(encoding="utf-8"))
    raw = (Path(folder) / f"{name}.bin").read_bytes()
    out, at = {}, 0
    for key, dt, size in head["columns"]:
        dtype = np.dtype(dt)
        out[key] = np.frombuffer(raw, dtype=dtype, count=size, offset=at).astype(dtype.newbyteorder("="))
        at += dtype.itemsize * size
    return head, out


def save_network(folder: Path, kind: str, net: Network, claim=lambda p: p) -> None:
    head = {"about": f"The {kind} network (P5-T1c, docs/plan/p5-t1-design.md 4 and 6.2). Junctions and links are "
                     "numbered from 1; a junction's links are in clockwise order, + where the link starts there and "
                     "- where it ends; positions in ten-millionths of a degree; lengths in decimetres; bearings in "
                     "tenths of a degree.",
            "type": kind, "junctions": net.junctions, "links": net.links, "names": net.names, "kinds": net.kinds,
            "classes": list(CLASSES), "junction_kinds": list(JUNCTION_KINDS), "flags": FLAG_WORDS,
            "feature_ids": net.feature_ids, "rings_with_no_junction": net.rings}
    save_columns(folder, f"network-{kind}", head, net.columns(), claim)


def load_network(folder: Path, kind: str) -> Network:
    head, cols = load_columns(folder, f"network-{kind}")
    return Network(**cols, names=head["names"], kinds=head["kinds"], feature_ids=head["feature_ids"],
                   rings=head.get("rings_with_no_junction", 0))


# The stage ------------------------------------------------------------------------------------------------------

def way_features(ctx_earlier: dict, previous: Path) -> dict[int, str]:
    """The feature of each way number, from the ways.json the osm-streets stage kept, each identifier taken through
    the match stage's aliases to the one the stage before has (design 3.3)."""
    data = json.loads((Path(previous) / "features.json").read_text(encoding="utf-8"))
    have = {r["id"] for r in data["records"]}
    alias = {a: r["id"] for r in data["records"] for a in r.get("aliases") or []}
    out: dict[int, str] = {}
    folder = ctx_earlier.get("osm-streets")
    if folder is None or not (Path(folder) / "ways.json").is_file():
        return out
    for fid, wids in json.loads((Path(folder) / "ways.json").read_text(encoding="utf-8"))["ways"].items():
        now = fid if fid in have else alias.get(fid)
        if now is None:
            continue
        for w in wids:
            out[int(w)] = now
    return out


def run(ctx) -> None:
    cfg = load_settings()
    roads = cfg["roads"]
    ctx.progress.line("Reading every road, street and path within the coverage again, unsimplified, with the points "
                      "that mark bus stops, crossings and stations.")
    out = osm_source.run_reading(ctx, "network", {"network": cfg})
    raw_r, raw_g = osm_source.load_boxes(out)
    way_r = [(r, g) for r, g in zip(raw_r, raw_g) if r.get("net") == "roads"]
    point_r = [(r, g) for r, g in zip(raw_r, raw_g) if r.get("net") == "points"]
    del raw_r, raw_g
    ways = ways_from([r for r, _g in way_r], [g for _r, g in way_r])
    del way_r
    ctx.progress.line(f"Read {len(ways.ids):,} ways with {len(ways.x):,} points, and {len(point_r):,} tagged points. "
                      "Finding the junctions where they share points.")

    net = build_network(ways, roads, cfg, way_features(ctx.earlier, Path(ctx.previous)))
    rec, geo = features.load_layers(Path(ctx.previous), set(roads.get("feature_layers") or []))
    by_near = features_by_nearness(net, rec, geo, float(cfg.get("feature_m", 5)))
    del rec, geo
    near = dead_ends_near_a_link(net, float(cfg.get("near_dead_end_m", 3)))

    for name in ("features.json", "shapes.wkb"):
        features.keep_file(Path(ctx.previous) / name, ctx.claim(Path(ctx.folder) / name))
    save_network(ctx.folder, "roads", net, ctx.claim)
    points = sorted(({**r, "at": [round(g.x, 7), round(g.y, 7)]} for r, g in point_r if g.geom_type == "Point"),
                    key=lambda r: r["id"])
    ctx.claim(Path(ctx.folder) / POINTS).write_text(
        json.dumps({"about": "The tagged points read for stop points and junctions of their own (P5-T1d, P5-T1e).",
                    "points": points}, ensure_ascii=False, separators=(",", ":"), sort_keys=True),
        encoding="utf-8", newline="\n")
    c = counts(net)
    c["links_given_a_feature_by_nearness"] = by_near
    c["dead_ends_near_a_link"] = len(near)
    c["tagged_points"] = len(points)
    ctx.claim(Path(ctx.folder) / REPORT).write_text(
        json.dumps({"roads": {"counts": c, "dead_ends_near_a_link": near}}, indent=1, ensure_ascii=False,
                   sort_keys=True), encoding="utf-8", newline="\n")
    k = c["junctions_by_kind"]
    ctx.progress.line(f"The roads and paths network: {c['links']:,} links and {c['junctions']:,} junctions: "
                      f"{k.get('junction', 0):,} where three or more links meet, {k.get('dead end', 0):,} dead ends, "
                      f"{k.get('name change point', 0):,} name change points.")
    ctx.progress.line("Links by class: " + ", ".join(f"{c['links_by_class'].get(n, 0):,} {n}, "
                                                     f"{c['km_by_class'].get(n, 0):,.0f} km" for n in CLASSES) + ".")
    ctx.progress.line(f"{c['links_with_a_feature']:,} links belong to a feature of the pack. {len(near):,} dead ends "
                      f"are within {cfg.get('near_dead_end_m', 3)} metres of another link; they are listed in "
                      f"{REPORT}.")
