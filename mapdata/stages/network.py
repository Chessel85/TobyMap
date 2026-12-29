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

The awkward places are then tidied by general rules, never road by road (P5-T1d, design 5.1 to 5.3, tidy):

* A roundabout whose ring closes and is no more than roundabout_m across is one junction, of kind roundabout, at the
  ring's middle; its ring links are dropped, and its links are listed in the order the traffic meets them, the way
  OpenStreetMap draws the ring, starting from the one nearest north of the middle.
* The two carriageways of a dual carriageway are paired: one way in opposite directions, of one name or number, the
  shorter lying side by side with the other within pair_m for pair_share of its length. Each records its partner;
  neither is changed.
* Junctions joined by a link under merge_m, or by a link up to pair_m that runs only between two paired
  carriageways, are one junction, of kind merged, at the middle of their positions, and the short links are dropped.
  A dead end, a name change point or a roundabout is never merged, and a merged junction is never more than group_m
  across.
* A highway=mini_roundabout point at a junction makes it a mini roundabout, its links clockwise where traffic keeps
  left and anticlockwise where it keeps right.

Slip roads and motorway junctions (P5-T13d, P5-T13e, DP293, DP295):

* A _link way of a motorway or trunk road is a slip road: its links have the flag "slip road" and its destinations,
  link_to, from its destination:ref and destination tags. Two slip road pieces join only where they go to the same
  places, and a slip road is never paired with its motorway as a carriageway, though OpenStreetMap often numbers it
  as the motorway.
* A highway=motorway_junction point gives its number and name to the junction at it, or the nearest junction of a
  slip road within 30 metres; a slip road leaving it with no destinations of its own takes the point's exit_to.
* With cut_at_left_out_roads (the world pack), the roads a car can use are looked for at each slip road's ends, and
  where one the network leaves out meets it, the slip road is cut there, a junction of kind "road left out" named
  by that road. Before, an off-slip and an on-slip that met only at such a road were one link from the motorway back
  to it, so the world's motorways had no way off.

A link whose junction has moved is carried on to it in a straight line, its length with it; its bearings stay those
of the real road.

Then the stop points are put on the links (P5-T1e, design 5.4, stop_points): each pedestrian crossing and level
crossing that is a point of a link's ways, each bus stop on the nearest road or service link within 25 metres, and
each bridge and tunnel, the stretch of a link whose ways are marked so, at its middle with its length. Each has its
link, its distance along it from the link's start, its category, its words (a bus stop's name, a crossing's kind, what
a bridge goes over, from the line-crossings stage), and its feature, where it is one, such as a bus stop's point of
interest. A stop point is never a junction: a crossing at a junction is left to the junction.

The railways and waterways are networks of their own, read in the same reading and built the same way (P5-T1f,
design 2.2, 2.3 and 5.5):

* Railways: every line of network.yaml's railway values without a service tag. The two tracks of one line are paired
  by the dual carriageways' rule without the one-way test, and short links merged as on the roads. Stations go on
  the nearest railway link, and level crossings on the railway link they are a point of.
* Waterways: rivers, canals, streams, ditches and drains. Each link runs downstream, the way OpenStreetMap draws
  them, and flows, but a canal. A junction where two or more links flow in and one flows out is a confluence, with its
  main river (rivers_meet); a downstream end within 100 metres of the sea is a mouth, with its sea, or one in a lake
  with its lake. Its stop points are its bridges, from the line-crossings stage, and its culverts.

The coastline is made from the pack's areas, not read (P5-T1g, design 5.5, coastline): the coast of the most detailed
of the counties, regions and countries, where their outlines meet the sea, found by the coast-stretches stage's own
functions (its slivers on the shore counted as sea, and its breaks under 100 metres joined over), simplified to 10
metres, within the coverage. Each link runs with its land on the left and records its land and sea. Its junctions are
tripoints, where a border reaches the coast, and the mouths of rivers and canals on the sea; where only the sea
changes is a name change point, and an island with neither is a loop.

The borders are made from the pack's areas too, one network for each administrative layer (P5-T1h, design 5.6,
borders): each edge of an area's outline, drawn with the area on its left, is matched with its neighbour's same edge
drawn the other way, as the areas of a layer meet exactly (AD-16), so each border is found once, with the area on each
side. An outline with no neighbour is on the sea, the most detailed sea there, or on nothing at the edge of the pack's
areas. The links are cut where three or more areas meet, the sea counted as one: tripoints, which include where a
border reaches the coast. Each records its left and right area in its own direction, so going round an area follows
its coast as well as its land borders.

Each network type is then cut to the coverage (P5-T1j, design 7, cut_to_coverage): a link that meets the coverage
is kept whole, as far as the junction at each of its ends, and every other link is dropped, with its stop points. A
junction kept outside the coverage that lost a link, or was a dead end, is an edge point, at a real OpenStreetMap
point, where the core carries on in the pack beside this one. In a pack with no coverage stage, the world, the whole
planet file is read in reading boxes, nothing is cut, and the dead ends on the 180 degree line are edge points. The
pack's own setting network is put over network.yaml (settings_for), so the world reads only its main roads, main
lines and rivers (DP287).

Memory (P5-T1la, docs/plan/p5-t1la-network-memory-report.md): England's roads and paths are 5.5 million ways with
40 million points, so the ways are held as columns, a reading box at a time (load_read), the network is made a step at
a time with each column let go when used, the shapes are simplified a block of links at a time, and features.json,
the ways' features and the crossings are read a record at a time, keeping only what the stage looks up. England's
stage peaks at about 9 GB; the networks are the same, byte for byte, as when everything was held at once.

The stage writes, beside the features of the stage before (kept unchanged):

* network-roads, network-railways, network-waterways, network-coast and network-borders-<layer>, each a .json
  and a .bin: the network, as a head (counts,
  word lists, names and features used, and the columns' names, types and lengths) and the columns one after another,
  little-endian (save_columns). The writing stage stores them in the pack (P5-T1i, mapcore.packs.network).
* network-points.json: the tagged points read for stop points and junctions of their own (P5-T1d, P5-T1e).
* network.json: the counts for the quality report, the stop points by category and those not placed, with why,
  the dead ends within 3 metres of another link, which may be roads drawn to stop short without sharing a point
  (design 3.1), and every roundabout, mini roundabout, pair of
  carriageways and merged junction, with the rings, roundabouts and merges kept as they were, so wrong ones can be
  found (design 5.7).
"""
from __future__ import annotations

import json
import math
from collections import defaultdict
from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np
import shapely
import yaml

from mapdata.pipeline import features
from mapdata.stages import osm_source

CONFIG = Path(__file__).resolve().parents[1] / "config" / "network.yaml"
REPORT = "network.json"
CROSSINGS = "crossings.json"   # the line-crossings stage's points, which name bridges and level crossings
POINTS = "network-points.json"
REL_FILE = "relationships.json"   # the relationships stage's file, passed on unchanged for the writing stage
SCALE = 10_000_000             # whole ten-millionths of a degree, as compact coordinates
METRES_PER_DEGREE = 111_320.0
# The junction kinds, in the order their numbers are stored (design 6.2). An edge point is where a network leaves the
# coverage, or in the world reaches the 180 degree line (P5-T1j). A tripoint
# is where three areas meet, counting the sea as one: on the coastline, where a border reaches the coast (P5-T1g).
# A road left out is where a slip road meets a road the network does not hold, in the world pack (P5-T13d).
JUNCTION_KINDS = ("junction", "dead end", "name change point", "edge point", "roundabout", "mini roundabout",
                  "merged", "confluence", "mouth", "tripoint", "road left out")
JUNCTION, DEAD_END, NAME_CHANGE, EDGE, ROUNDABOUT_J, MINI, MERGED, CONFLUENCE, MOUTH, TRIPOINT, LEFT_OUT = range(11)
# Each link's class: the roads network's three (design 2.1), and one each for the railways and waterways (P5-T1f)
# and the coastline (P5-T1g), and the borders (P5-T1h).
CLASSES = ("road", "service", "path", "railway", "waterway", "coast", "border")
# The network types read from the planet file, in the order they are built (P5-T1f). The coastline, "coast", is made
# from the pack's areas after them (P5-T1g), and the borders too, "borders-" and the layer's key for each
# administrative layer (P5-T1h).
NETWORK_TYPES = ("roads", "railways", "waterways")
# Each link's flags (design 6.2).
ONE_WAY_FORWARDS, ONE_WAY_BACKWARDS, ROUNDABOUT, FLOWS, OFF_COVERAGE, SLIP = 1, 2, 4, 8, 16, 32
FLAG_WORDS = {"one way forwards": ONE_WAY_FORWARDS, "one way backwards": ONE_WAY_BACKWARDS,
              "part of a roundabout": ROUNDABOUT, "flows": FLOWS, "runs off the coverage": OFF_COVERAGE,
              "slip road": SLIP}
# WGS 84
_A = 6_378_137.0
_E2 = 6.694379990141317e-3


def load_settings(path: Path = CONFIG) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def settings_for(stage: dict | None, path: Path = CONFIG) -> dict:
    """network.yaml's settings, with the pack's own for this stage, its setting "network", put over them (P5-T1j):
    each of its parts that is a dictionary replaces the same keys of network.yaml's part, each of its other values the
    whole value. So the world pack reads only motorways and trunk roads with roads: {classes: ..., left_out: {}}."""
    cfg = load_settings(path)
    for key, value in ((stage or {}).get("network") or {}).items():
        if isinstance(value, dict) and isinstance(cfg.get(key), dict):
            cfg[key] = {**cfg[key], **value}
        else:
            cfg[key] = value
    return cfg


def fingerprint_extra(stage: dict) -> dict:
    """The tags and measures are in network.yaml, so changing it makes the stage run again."""
    return {"network": settings_for(stage)}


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


def is_slip(tags: dict, roads: dict) -> bool:
    """Whether a road way is a slip road: a _link way of a kind in slip_kinds, motorway_link or trunk_link (P5-T13e)."""
    highway = tags.get("highway") or ""
    return highway.endswith("_link") and highway.removesuffix("_link") in (roads.get("slip_kinds") or ())


def slip_to(tags: dict) -> str:
    """Where a slip road's signs say it goes: its destination:ref values, then its destination values, each once,
    joined by ";", as OpenStreetMap lists them: "M3;Winchester" (P5-T13e). Empty for none."""
    out: list[str] = []
    for key in ("destination:ref", "destination"):
        for v in (tags.get(key) or "").split(";"):
            v = v.strip()
            if v and v not in out:
                out.append(v)
    return ";".join(out)


def name_of(tags: dict) -> str:
    return ((tags.get("name:en") or "").strip() or (tags.get("name") or "").strip())


def railways_query(railways: dict) -> str:
    """The railway lines, without sidings, yards, spurs and crossovers (any service tag) (design 2.2); only those of
    the setting usage's values where it is given, as the world pack's main lines (P5-T1j)."""
    usage = railways.get("usage") or []
    return f"w[railway={','.join(railways['kinds'])}][!service]" + (f"[usage={','.join(usage)}]" if usage else "")


def waterways_query(waterways: dict) -> str:
    return f"w[waterway={','.join(waterways['kinds'])}]"


def query_of(cfg: dict) -> str:
    """The one query for every network type's ways and the tagged points."""
    return ", ".join([roads_query(cfg["roads"]), railways_query(cfg["railways"]), waterways_query(cfg["waterways"]),
                      cfg["points_query"]])


def networks_of(tags: dict, cfg: dict) -> list[tuple[str, str, str]]:
    """The network types a way with these tags is on, each as (network type, kind, class). A way can be on two, such
    as a tram line drawn along a street."""
    out = []
    found = classify(tags, cfg["roads"])
    if found is not None:
        out.append(("roads", *found))
    railway = tags.get("railway") or ""
    usage = cfg["railways"].get("usage") or []
    if railway in cfg["railways"]["kinds"] and not tags.get("service") and \
            (not usage or (tags.get("usage") or "") in usage):
        out.append(("railways", railway, "railway"))
    waterway = tags.get("waterway") or ""
    if waterway in cfg["waterways"]["kinds"]:
        out.append(("waterways", waterway, "waterway"))
    return out


# Reading --------------------------------------------------------------------------------------------------------

def read(source, cfg: dict, box=None, seen: set | None = None):
    """Each way of the networks and each tagged point in the box (or everywhere), as (record, shape): a way's record
    has net, its network type (roads, railways or waterways), its kind and class and the tags kept, and comes once for
    each network type it is on; a point's has net "points" and its tags kept."""
    roads = cfg["roads"]
    cut = bool(roads.get("cut_at_left_out_roads"))
    slip_ends: set[tuple[int, int]] = set()
    for o in source.query(query_of(cfg), box, seen):
        g = o.shape
        if g is None or g.is_empty:
            continue
        if o.kind == "way":
            if g.geom_type != "LineString":
                continue   # a pedestrian area is not a line
            kept = {k: o.tags[k] for k in cfg["way_tags"] if o.tags.get(k)}
            for net, kind, cls in networks_of(o.tags, cfg):
                yield {"id": o.id, "net": net, "kind": kind, "class": cls, **kept}, g
            if cut and is_slip(o.tags, roads):
                c = shapely.get_coordinates(g)
                for px, py in (c[0], c[-1]):
                    slip_ends.add((int(round(px * SCALE)), int(round(py * SCALE))))
        elif o.kind == "node":
            r = {"id": o.id, "net": "points"}
            r.update({k: o.tags[k] for k in cfg["point_tags"] if o.tags.get(k)})
            yield r, g
    for x, y in sorted(slip_ends):
        road = _left_out_road(source, roads, x, y)
        if road is not None:
            yield {"id": f"left-out:{x},{y}", "net": "points", "left_out": road}, shapely.Point(x / SCALE, y / SCALE)


LEFT_OUT_BOX = 2e-7   # degrees round a slip road's end in which the roads left out are looked for


def _left_out_road(source, roads: dict, x: int, y: int) -> str | None:
    """The name or number ("" for none) of a road the network leaves out that has a point exactly at (x, y), in
    ten-millionths of a degree, a slip road's end; None where there is none (P5-T13d)."""
    lon, lat = x / SCALE, y / SCALE
    box = [lon - LEFT_OUT_BOX, lat - LEFT_OUT_BOX, lon + LEFT_OUT_BOX, lat + LEFT_OUT_BOX]
    found = None
    for o in source.query(roads.get("left_out_query") or "w[highway]", box):
        if o.kind != "way" or classify(o.tags, roads) is not None or o.shape is None or o.shape.is_empty:
            continue
        c = np.rint(shapely.get_coordinates(o.shape) * SCALE).astype(np.int64)
        if not np.any((c[:, 0] == x) & (c[:, 1] == y)):
            continue
        words = name_of(o.tags) or (o.tags.get("ref") or "").strip()
        if found is None or (words and not found):
            found = words
    return found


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
        got = defaultdict(int)
        for r in recs:
            got[r["net"]] += 1
        osm_source.save_box(request, out, n, recs, geoms)
        source.say(f"Reading box {n + 1} of {len(boxes)}: {got['roads']:,} roads, streets and paths, "
                   f"{got['railways']:,} railway lines, {got['waterways']:,} rivers, canals and streams, and "
                   f"{got['points']:,} tagged points.")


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


def load_read(out: Path) -> tuple[dict[str, Ways], list]:
    """The reading boxes' ways as columns for each network type, and the tagged points as (record, shape), a box at a
    time, so the ways are never all held as records and shapes (P5-T1la). The same as ways_from on all the records:
    the ways in order of their numbers, positions in whole ten-millionths of a degree (here as 32-bit numbers, which
    hold any longitude), and ways with the same tags sharing one dictionary of them, without the way's number."""
    shared: dict[tuple, dict] = {}
    parts: dict[str, list] = {t: [] for t in NETWORK_TYPES}
    point_r = []
    for folder in sorted(Path(out).glob("box-*")):
        recs, geoms = features.load(folder)
        by: dict[str, tuple[list, list, list]] = {t: ([], [], []) for t in NETWORK_TYPES}
        for r, g in zip(recs, geoms):
            net = r.get("net")
            if net == "points":
                point_r.append((r, g))
            elif net in by:
                tags = {k: v for k, v in r.items() if k != "id"}
                key = tuple(sorted(tags.items()))
                by[net][0].append(int(str(r["id"]).rpartition("w")[2]))
                by[net][1].append(shared.setdefault(key, tags))
                by[net][2].append(g)
        del recs, geoms
        for t, (ids, tags, gs) in by.items():
            if not ids:
                continue
            coords, which = shapely.get_coordinates(np.array(gs, dtype=object), return_index=True)
            parts[t].append((np.array(ids, dtype=np.int64), tags, np.bincount(which, minlength=len(ids)),
                             np.rint(coords[:, 0] * SCALE).astype(np.int32),
                             np.rint(coords[:, 1] * SCALE).astype(np.int32)))
            del coords, which, gs
    out_ways: dict[str, Ways] = {}
    for t in NETWORK_TYPES:
        got = parts.pop(t)
        if not got:
            e = np.zeros(0, dtype=np.int32)
            out_ways[t] = Ways(np.zeros(0, dtype=np.int64), [], np.zeros(1, dtype=np.intp), e, e)
            continue
        ids = np.concatenate([p[0] for p in got])
        tags = [d for p in got for d in p[1]]
        counts = np.concatenate([p[2] for p in got]).astype(np.intp)
        x = np.concatenate([p[3] for p in got])
        y = np.concatenate([p[4] for p in got])
        del got
        order = np.argsort(ids, kind="stable")
        old = _offsets(counts)
        counts = counts[order]
        offsets = _offsets(counts)
        src = np.repeat(old[:-1][order] - offsets[:-1], counts) + np.arange(int(offsets[-1]), dtype=np.intp)
        out_ways[t] = Ways(ids[order], [tags[i] for i in order.tolist()], offsets, x[src], y[src])
        del ids, tags, x, y, src, old
    return out_ways, point_r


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
    link_partner: np.ndarray     # int32, the other carriageway of a dual carriageway (a link number), 0 for none
    shape_count: np.ndarray      # int32, points of each link's simplified shape
    shape_x: np.ndarray          # int32
    shape_y: np.ndarray          # int32
    way_count: np.ndarray        # int32, OpenStreetMap ways of each link
    way_ids: np.ndarray          # int64
    names: list[str] = field(default_factory=list)
    kinds: list[str] = field(default_factory=list)
    feature_ids: list[str] = field(default_factory=list)
    rings: int = 0               # rings with no junction, given a name change point
    # Stop points (P5-T1e, design 5.4), in order of link, distance along it and category.
    stop_link: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))       # link number
    stop_along_dm: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.uint32))  # from the link's start
    stop_category: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.uint8))   # STOP_CATEGORIES
    stop_words: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))      # names, -1 for none
    stop_feature: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.int32))    # feature_ids, -1
    stop_length_dm: np.ndarray = field(default_factory=lambda: np.zeros(0, dtype=np.uint32))  # a bridge's, else 0
    # Waterways (P5-T1f, design 5.5), one of each for every junction: a confluence's main river (a link number, 0 for
    # none), and the sea or lake a mouth reaches (an index into feature_ids, -1 for none).
    junction_main: np.ndarray | None = None      # int32
    junction_water: np.ndarray | None = None     # int32
    # The coastline and borders (P5-T1g, P5-T1h, design 6.2), one of each for every link: the areas on its left and
    # right in its own direction, as indexes into feature_ids, -1 for none. A coast link has its land on the left and
    # its sea on the right.
    link_left: np.ndarray | None = None          # int32
    link_right: np.ndarray | None = None         # int32
    # Slip roads and motorway junctions (P5-T13e, DP293): a slip road's destinations, as its signs give them, "M3;
    # Winchester", an index into names, -1 for none; and a junction's number and name, from the motorway junction's
    # point there, indexes into names, -1 for none. A road left out's name is the left-out road's (P5-T13d).
    link_to: np.ndarray | None = None            # int32
    junction_ref: np.ndarray | None = None       # int32
    junction_name: np.ndarray | None = None      # int32

    def __post_init__(self):
        if self.junction_main is None:
            self.junction_main = np.zeros(len(self.junction_x), dtype=np.int32)
        if self.junction_water is None:
            self.junction_water = np.full(len(self.junction_x), -1, dtype=np.int32)
        if self.link_left is None:
            self.link_left = np.full(len(self.link_start), -1, dtype=np.int32)
        if self.link_right is None:
            self.link_right = np.full(len(self.link_start), -1, dtype=np.int32)
        if self.link_to is None:
            self.link_to = np.full(len(self.link_start), -1, dtype=np.int32)
        if self.junction_ref is None:
            self.junction_ref = np.full(len(self.junction_x), -1, dtype=np.int32)
        if self.junction_name is None:
            self.junction_name = np.full(len(self.junction_x), -1, dtype=np.int32)

    @property
    def stops(self) -> int:
        return len(self.stop_link)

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
           "link_leave", "link_arrive", "link_partner", "shape_count", "shape_x", "shape_y", "way_count", "way_ids",
           "stop_link", "stop_along_dm", "stop_category", "stop_words", "stop_feature", "stop_length_dm",
           "junction_main", "junction_water", "link_left", "link_right", "link_to", "junction_ref", "junction_name")
# The stop point categories, in the order their numbers are stored (design 5.4, 6.2).
# A culvert (tunnel=culvert), where a waterway goes under a road, is told from a tunnel as the line-crossings stage
# tells them (P5-T1f).
STOP_CATEGORIES = ("bus stop", "pedestrian crossing", "level crossing", "station", "bridge", "tunnel", "culvert")
BUS_STOP, CROSSING, LEVEL_CROSSING, STATION, BRIDGE, TUNNEL, CULVERT = range(7)


def _chains(n_seg: int, joined: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """The segments joined into chains. A segment's side 0 is its start and side 1 its end; joined[2 * segment +
    side] is 2 * segment + side of the segment end it is joined to, -1 for none. Returns, for each place in the
    chains in order, its segment and whether it runs reversed, and for each chain where it starts in those and
    whether it is a ring. The chains are in order of their lowest segment, and each runs so its lowest segment goes
    forwards, a ring starting from it. Held as compact arrays, not as Python tuples, so England's 15 million or so
    segments fit in memory (P5-T1la)."""
    from array import array

    nxt = array("q", joined.astype(np.int64).tobytes())
    seen = bytearray(n_seg)
    seq_seg = array("q")
    seq_rev = array("b")
    starts = array("q")
    ring_of = bytearray()
    for s in range(n_seg):
        if seen[s]:
            continue
        seg, side, ring = s, 0, False
        while True:                           # back to the chain's free end, or round to where it began
            t = nxt[2 * seg + side]
            if t < 0:
                break
            seg, side = t >> 1, 1 - (t & 1)
            if seg == s and side == 0:
                ring = True
                break
        seg, enter = (s, 0) if ring else (seg, side)
        begin = len(seq_seg)
        lowest_rev = False
        while True:
            seq_seg.append(seg)
            seq_rev.append(enter)
            seen[seg] = 1
            if seg == s:
                lowest_rev = enter == 1
            t = nxt[2 * seg + 1 - enter]
            if t < 0:
                break
            seg, enter = t >> 1, t & 1
            if ring and seg == s:
                break
        if not ring and lowest_rev:
            part = seq_seg[begin:]
            part.reverse()
            seq_seg[begin:] = part
            flipped = array("b", (1 - r for r in reversed(seq_rev[begin:])))
            seq_rev[begin:] = flipped
        starts.append(begin)
        ring_of.append(1 if ring else 0)
    return (np.frombuffer(seq_seg, dtype=np.int64).astype(np.intp),
            np.frombuffer(seq_rev, dtype=np.int8).astype(bool),
            np.frombuffer(starts, dtype=np.int64).astype(np.intp),
            np.frombuffer(bytes(ring_of), dtype=np.uint8).astype(bool))


def _first_seen(tokens: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Tokens (whole numbers, -1 for none) numbered in the order each is first seen, as dict.setdefault numbers
    them in a loop: the numbers (-1 kept), and the tokens in that order."""
    out = np.full(len(tokens), -1, dtype=np.int32)
    have = np.flatnonzero(tokens >= 0)
    if not len(have):
        return out, np.zeros(0, dtype=np.int64)
    u, first, inv = np.unique(tokens[have], return_index=True, return_inverse=True)
    order = np.argsort(first, kind="stable")
    rank = np.empty(len(u), dtype=np.int32)
    rank[order] = np.arange(len(u), dtype=np.int32)
    out[have] = rank[inv.reshape(-1)]
    return out, u[order]


class WayFeatures:
    """The feature of each way number, as two sorted columns and the features' identifiers, not as a dictionary of
    millions of entries (P5-T1la). Where a way was given two features, the last given is kept, as a dictionary
    would."""

    def __init__(self, way_ids=(), feature=(), feature_ids=()):
        ids = np.asarray(way_ids, dtype=np.int64)
        feat = np.asarray(feature, dtype=np.int32)
        if len(ids):
            last = len(ids) - 1 - np.unique(ids[::-1], return_index=True)[1]   # the last of each way number
            ids, feat = ids[last], feat[last]
        self.ids, self.feature, self.feature_ids = ids, feat, list(feature_ids)

    @classmethod
    def of(cls, way_feature) -> "WayFeatures":
        if isinstance(way_feature, WayFeatures):
            return way_feature
        way_feature = way_feature or {}
        fids: dict[str, int] = {}
        feat = [fids.setdefault(f, len(fids)) for f in way_feature.values()]
        return cls(list(way_feature.keys()), feat, list(fids))

    def __len__(self) -> int:
        return len(self.ids)

    def get(self, way_id: int) -> str | None:
        i = int(np.searchsorted(self.ids, way_id))
        return self.feature_ids[self.feature[i]] if i < len(self.ids) and self.ids[i] == way_id else None

    def of_ways(self, way_ids: np.ndarray) -> np.ndarray:
        """The feature number of each way number, -1 for none."""
        if not len(self.ids):
            return np.full(len(way_ids), -1, dtype=np.int32)
        i = np.minimum(np.searchsorted(self.ids, way_ids), len(self.ids) - 1)
        return np.where(self.ids[i] == way_ids, self.feature[i], -1).astype(np.int32)


CHUNK = 1 << 20   # points worked on at once where a whole column of temporary numbers is not needed (P5-T1la)


def _steps(x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """The metres of each step from a point to the next (_step_metres), a chunk of points at a time."""
    n = len(x)
    out = np.zeros(max(n - 1, 0))
    for a in range(0, n - 1, CHUNK):
        b = min(a + CHUNK, n - 1)
        dx, dy = _step_metres(x[a:b + 1], y[a:b + 1])
        out[a:b] = np.hypot(dx, dy)
    return out


def build_network(ways: Ways, roads: dict, settings: dict, way_feature=None,
                  network_type: str = "roads", cut_at: np.ndarray | None = None) -> Network:
    """The network of these ways (design 4): junctions, links and name change points, each link's attributes and
    bearings, and each junction's links in clockwise order. way_feature gives the feature of each way number, where
    known, as a dictionary or WayFeatures. roads: the settings of the network type, network.yaml's roads, railways or
    waterways.

    A road's one-way tags make its link one way. A waterway's link runs the way its ways are drawn, downstream, and
    flows, unless its kind has no flow, a canal (design 5.5): its pieces are joined only where they are drawn the same
    way, as one-way pieces are, so a link's start is always upstream. A railway's links have no direction.

    The coastline (P5-T1g) and the borders (P5-T1h) are drawn with the land on their left: its pieces too are joined only where drawn the same way,
    and have no flags. A way whose tags have sides, (left, right) as feature identifiers, gives its link link_left and
    link_right, and pieces join only where their sides agree. cut_at: point identifiers (point_key) where links are
    always cut, though only two pieces meet there, as at a river's mouth on the coast; each is a name change point
    for the caller to make what it is.

    Each column is let go as soon as it is used, and the Python objects are one for each different set of tags, not
    one for each way, so England's roads fit in memory (P5-T1la)."""
    wf = WayFeatures.of(way_feature)
    bearing_m = float(settings.get("bearing_m", 15))
    tol_m = float(settings.get("tolerance_m", 2))

    # Each different set of tags's attributes, and the key that must match for two pieces to be one link. Ways that
    # share a tags dictionary share its attributes.
    n_way = len(ways.ids)
    tag_no: dict[int, int] = {}
    tag_list: list[dict] = []
    from array import array
    tidx_a = array("i")
    for t in ways.tags:
        j = tag_no.get(id(t))
        if j is None:
            j = tag_no[id(t)] = len(tag_list)
            tag_list.append(t)
        tidx_a.append(j)
    tidx = np.frombuffer(tidx_a, dtype=np.int32).astype(np.intp) if n_way else np.zeros(0, dtype=np.intp)
    del tidx_a, tag_no
    n_tag = len(tag_list)
    t_kind = [t["kind"] for t in tag_list]
    t_cls = np.array([CLASSES.index(t["class"]) for t in tag_list], dtype=np.uint8)
    t_name = [name_of(t) for t in tag_list]
    t_ref = [(t.get("ref") or "").strip() for t in tag_list]
    t_sides = [tuple(t.get("sides") or ()) for t in tag_list]
    if network_type == "roads":
        t_ow = [one_way(t, t["kind"], roads) for t in tag_list]
        t_ring = [(t.get("junction") or "") in roads.get("roundabout", ()) for t in tag_list]
    elif _sided(network_type):
        t_ow, t_ring = [1] * n_tag, [False] * n_tag   # joined only where drawn the same way: land stays on the left
    else:
        t_ow = [int(network_type == "waterways" and t["kind"] not in roads.get("no_flow", ())) for t in tag_list]
        t_ring = [False] * n_tag
    t_slip = [network_type == "roads" and is_slip(t, roads) for t in tag_list]
    t_to = [slip_to(t) if sl else "" for t, sl in zip(tag_list, t_slip)]
    codes: dict[tuple, int] = {}
    t_key = np.array([codes.setdefault((t_name[i], t_ref[i], t_kind[i], t_cls[i], t_ring[i], t_sides[i], t_slip[i],
                                        t_to[i]), len(codes)) for i in range(n_tag)], dtype=np.int64)
    t_oneway = np.array(t_ow, dtype=np.int8)
    del codes

    # The points, with repeated points of a way dropped, and ways of fewer than two points left out.
    way_of = np.repeat(np.arange(n_way, dtype=np.int32), np.diff(ways.offsets))
    keep = np.ones(len(ways.x), dtype=bool)
    if len(ways.x):
        keep[1:] = ~((ways.x[1:] == ways.x[:-1]) & (ways.y[1:] == ways.y[:-1]) & (way_of[1:] == way_of[:-1]))
    counts = np.bincount(way_of[keep], minlength=n_way)
    live = counts >= 2
    keep &= live[way_of]
    x, y, way_of = ways.x[keep], ways.y[keep], way_of[keep]
    del keep
    counts = counts * live
    offsets = np.zeros(n_way + 1, dtype=np.intp)
    np.cumsum(counts, out=offsets[1:])
    firsts, lasts = offsets[:-1][live], offsets[1:][live] - 1
    del counts, live, offsets

    # Each point counted, 1 at a way's end and 2 in its middle (design 4.1).
    is_end = np.zeros(len(x), dtype=bool)
    is_end[firsts] = True
    is_end[lasts] = True
    del firsts, lasts
    keys = point_key(x, y)
    uniq, uid = np.unique(keys, return_inverse=True)
    del keys
    uid = uid.astype(np.int32 if len(uniq) < 2 ** 31 else np.intp).reshape(-1)
    weight = np.bincount(uid, weights=np.where(is_end, 1, 2), minlength=len(uniq)).astype(np.int64)
    forced = np.zeros(len(uniq), dtype=bool)
    if cut_at is not None and len(cut_at):
        forced = np.isin(uniq, np.asarray(cut_at, dtype=np.int64))

    # The ways cut at every way end, dead end and junction, and the points of cut_at, into segments.
    cut = np.flatnonzero(is_end | (weight[uid] != 2) | forced[uid])
    del is_end
    inside = way_of[cut[:-1]] == way_of[cut[1:]]   # a way's first and last points are cuts, so a pair across two
    sa, sb = cut[:-1][inside], cut[1:][inside]     # ways is not
    del cut, inside
    seg_way = way_of[sa].astype(np.intp)
    del way_of
    n_seg = len(sa)

    # Segments joined end to end at a point counted 2, when they are of one road (design 4.2).
    inc_uid = np.concatenate([uid[sa], uid[sb]])
    ends_at = np.bincount(inc_uid, minlength=len(uniq))
    two = np.flatnonzero((weight[inc_uid] == 2) & (ends_at[inc_uid] == 2) & ~forced[inc_uid])
    two = two[np.argsort(inc_uid[two], kind="stable")]
    del inc_uid, ends_at
    pa, pb = two[0::2], two[1::2]
    del two
    ga, da, gb, db = pa % n_seg if n_seg else pa, pa // max(n_seg, 1), pb % n_seg if n_seg else pb, pb // max(n_seg, 1)
    wa, wb = tidx[seg_way[ga]], tidx[seg_way[gb]]
    same_dir = da != db
    ok = (t_key[wa] == t_key[wb]) & np.where(same_dir, t_oneway[wa] == t_oneway[wb], t_oneway[wa] == -t_oneway[wb])
    joined = np.full(2 * n_seg, -1, dtype=np.int64)
    joined[2 * ga[ok] + da[ok]] = 2 * gb[ok] + db[ok]
    joined[2 * gb[ok] + db[ok]] = 2 * ga[ok] + da[ok]
    del pa, pb, ga, da, gb, db, wa, wb, same_dir, ok
    S, R, chain_at, ring_flag = _chains(n_seg, joined)
    del joined
    n_link = len(chain_at)
    per_chain = np.diff(np.append(chain_at, len(S)))
    C = np.repeat(np.arange(n_link, dtype=np.intp), per_chain)
    F = np.zeros(len(S), dtype=bool)
    F[chain_at] = True

    # Each chain's points, in order: a segment's first point is left out after the first, as it is the last
    # segment's last. Worked out a block of segments at a time.
    skip = (~F).astype(np.intp)
    cnt = sb[S] - sa[S] + 1 - skip
    link_pts = np.bincount(C, weights=cnt, minlength=n_link).astype(np.intp)
    total = int(cnt.sum())
    lx = np.empty(total, dtype=x.dtype)
    ly = np.empty(total, dtype=y.dtype)
    luid = np.empty(total, dtype=uid.dtype)
    at_pt = 0
    block = max(CHUNK // 8, 1)
    for a in range(0, len(S), block):
        s_, r_, k_, c_ = S[a:a + block], R[a:a + block], skip[a:a + block], cnt[a:a + block]
        n_ = int(c_.sum())
        base = np.repeat(np.cumsum(c_) - c_, c_)
        off = np.arange(n_, dtype=np.intp) - base
        del base
        idx = np.where(np.repeat(r_, c_), np.repeat(sb[s_] - k_, c_) - off, np.repeat(sa[s_] + k_, c_) + off)
        del off
        lx[at_pt:at_pt + n_] = x[idx]
        ly[at_pt:at_pt + n_] = y[idx]
        luid[at_pt:at_pt + n_] = uid[idx]
        at_pt += n_
        del idx
    del x, y, uid, skip, cnt, sa, sb

    # A ring with no junction starts and ends at its most northerly point, a name change point.
    rings = np.flatnonzero(ring_flag).tolist()   # joined only at points counted 2, so no junction
    if rings:
        lo = _offsets(link_pts)
        for k in rings:
            s, e = lo[k], lo[k + 1]
            px, py, pu = lx[s:e - 1], ly[s:e - 1], luid[s:e - 1]
            top = int(np.lexsort((px, -py.astype(np.int64)))[0])
            lx[s:e] = np.append(np.roll(px, -top), px[top])
            ly[s:e] = np.append(np.roll(py, -top), py[top])
            luid[s:e] = np.append(np.roll(pu, -top), pu[top])
    lo = _offsets(link_pts)
    start_uid, end_uid = luid[lo[:-1]].astype(np.intp), luid[lo[1:] - 1].astype(np.intp)
    del luid

    # Junctions: every link end, numbered from 1 in order of position.
    ends = np.unique(np.concatenate([start_uid, end_uid]))
    number = np.zeros(len(uniq), dtype=np.int64)
    number[ends] = np.arange(1, len(ends) + 1)
    w = weight[ends]
    jkind = np.where(w == 1, DEAD_END, np.where(w == 2, NAME_CHANGE, JUNCTION)).astype(np.uint8)
    ju = uniq[ends]
    jy = ((ju >> 32) - 900_000_000).astype(np.int32)
    jx = ((ju & 0xFFFFFFFF) - 1_800_000_000).astype(np.int32)
    del uniq, weight, w, ju
    link_start, link_end = number[start_uid].astype(np.int32), number[end_uid].astype(np.int32)
    del number, start_uid, end_uid

    # Lengths and bearings, from the unsimplified points.
    step = _steps(lx, ly)
    if len(lo) > 2:
        step[lo[1:-1] - 1] = 0.0   # no step from one link's last point to the next link's first
    along = np.zeros(len(lx))
    np.cumsum(step, out=along[1:])
    del step
    first_at, last_at = along[lo[:-1]], along[lo[1:] - 1]
    length = last_at - first_at
    reach = np.minimum(bearing_m, length)
    leave_pt = _point_at(along, lx, ly, first_at + reach, lo)
    arrive_pt = _point_at(along, lx, ly, last_at - reach, lo)
    del along, first_at, last_at, reach
    sx, sy = lx[lo[:-1]], ly[lo[:-1]]
    ex, ey = lx[lo[1:] - 1], ly[lo[1:] - 1]
    leave = _bearing_between(sx, sy, *leave_pt)
    arrive = _bearing_between(*arrive_pt, ex, ey)
    del sx, sy, ex, ey, leave_pt, arrive_pt

    # Each link's words and flags, from its first segment's way; its ways and its feature.
    first_seg = S[chain_at]
    wi = seg_way[first_seg]
    ti = tidx[wi]
    r0 = R[chain_at]
    word_no: dict[str, int] = {}
    t_name_no = np.array([word_no.setdefault(n, len(word_no)) if n else -1 for n in t_name], dtype=np.int64)
    t_ref_no = np.array([word_no.setdefault(n, len(word_no)) if n else -1 for n in t_ref], dtype=np.int64)
    t_to_no = np.array([word_no.setdefault(n, len(word_no)) if n else -1 for n in t_to], dtype=np.int64)
    words = list(word_no)
    del word_no
    got, order = _first_seen(np.stack([t_name_no[ti], t_ref_no[ti], t_to_no[ti]], axis=1).reshape(-1)) if n_link \
        else (np.zeros(0, dtype=np.int32), np.zeros(0, dtype=np.int64))
    l_name, l_ref, l_to = got[0::3].copy(), got[1::3].copy(), got[2::3].copy()
    names = [words[i] for i in order.tolist()]
    kind_no: dict[str, int] = {}
    t_kind_no = np.array([kind_no.setdefault(k, len(kind_no)) for k in t_kind], dtype=np.int64)
    kind_words = list(kind_no)
    got, order = _first_seen(t_kind_no[ti])
    l_kind = got.astype(np.uint8)
    kinds = [kind_words[i] for i in order.tolist()]
    l_class = t_cls[ti]
    o = t_oneway[ti].astype(np.int64) * np.where(r0, -1, 1)
    if network_type == "waterways":
        # A chain of flowing pieces is drawn one way throughout, and runs so its lowest piece goes forwards.
        l_flags = np.where(o != 0, FLOWS, 0).astype(np.uint8)
    elif _sided(network_type):
        l_flags = np.zeros(n_link, dtype=np.uint8)
    else:
        t_round = np.array(t_ring, dtype=bool)
        t_sl = np.array(t_slip, dtype=bool)
        l_flags = (np.where(o > 0, ONE_WAY_FORWARDS, np.where(o < 0, ONE_WAY_BACKWARDS, 0)) |
                   np.where(t_round[ti], ROUNDABOUT, 0) | np.where(t_sl[ti], SLIP, 0)).astype(np.uint8)

    # Each link's ways, each once, in the order the link meets them.
    cw = seg_way[S]
    pos = np.lexsort((np.arange(len(S), dtype=np.intp), cw, C))
    first = np.ones(len(pos), dtype=bool)
    first[1:] = (C[pos][1:] != C[pos][:-1]) | (cw[pos][1:] != cw[pos][:-1])
    kept = np.sort(pos[first])
    del pos, first
    link_of_way = C[kept]
    way_ids = ways.ids[cw[kept]].astype(np.int64)
    way_count = np.bincount(link_of_way, minlength=n_link).astype(np.int32)
    del cw, kept

    # A link's feature: that of the first of its ways with one. Its areas either side from its tags' sides.
    f_of = wf.of_ways(way_ids)
    has = np.flatnonzero(f_of >= 0)
    l_wayf = np.full(n_link, -1, dtype=np.int64)
    if len(has):
        lk, at_first = np.unique(link_of_way[has], return_index=True)
        l_wayf[lk] = f_of[has[at_first]]
    del f_of, has, link_of_way
    token_words = list(wf.feature_ids)
    side_no: dict[str, int] = {f: i for i, f in enumerate(token_words)} if any(t_sides) else {}
    t_left = np.full(n_tag, -1, dtype=np.int64)
    t_right = np.full(n_tag, -1, dtype=np.int64)
    for i, sd in enumerate(t_sides):
        if sd:
            for side, col in zip(sd, (t_left, t_right)):
                if side:
                    if side not in side_no:
                        side_no[side] = len(token_words)
                        token_words.append(side)
                    col[i] = side_no[side]
    left_t, right_t = t_left[ti], t_right[ti]
    left_t, right_t = np.where(r0, right_t, left_t), np.where(r0, left_t, right_t)
    got, order = _first_seen(np.stack([l_wayf, left_t, right_t], axis=1).reshape(-1)) if n_link else \
        (np.zeros(0, dtype=np.int32), np.zeros(0, dtype=np.int64))
    l_feature, l_left, l_right = got[0::3].copy(), got[1::3].copy(), got[2::3].copy()
    features_used = [token_words[i] for i in order.tolist()]
    del got, order, l_wayf, left_t, right_t

    # The shapes, simplified to tol_m with both ends exact.
    shape_count, shape_x, shape_y = _simplify(lx, ly, link_pts, tol_m)
    del lx, ly

    # Each junction's links in clockwise order of their bearing leaving it (design 4.4).
    nums = np.arange(1, n_link + 1, dtype=np.int64)
    at = np.concatenate([link_start, link_end]).astype(np.int64)
    signed = np.concatenate([nums, -nums])
    out_b = np.concatenate([np.round(leave * 10) % 3600, np.round((arrive + 180) % 360 * 10) % 3600])
    order = np.lexsort((np.abs(signed), signed < 0, out_b, at))
    j_links = signed[order].astype(np.int32)
    j_count = np.bincount(at - 1, minlength=len(ends)).astype(np.int32)

    return Network(
        junction_x=jx, junction_y=jy, junction_kind=jkind, junction_count=j_count, junction_links=j_links,
        link_start=link_start, link_end=link_end,
        link_name=l_name, link_ref=l_ref, link_kind=l_kind, link_class=l_class, link_flags=l_flags,
        link_feature=l_feature, link_length_dm=np.round(length * 10).astype(np.uint32),
        link_leave=(np.round(leave * 10) % 3600).astype(np.uint16),
        link_arrive=(np.round(arrive * 10) % 3600).astype(np.uint16), link_partner=np.zeros(n_link, dtype=np.int32),
        shape_count=shape_count, shape_x=shape_x, shape_y=shape_y,
        way_count=way_count, way_ids=way_ids,
        names=names, kinds=kinds, feature_ids=features_used, rings=len(rings),
        link_left=l_left, link_right=l_right, link_to=l_to.astype(np.int32))


def _sided(network_type: str) -> bool:
    """Whether a network type's links have an area on each side, drawn with the first on the left: the coastline and
    the borders."""
    return network_type == "coast" or network_type.startswith("borders-")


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
    off = _offsets(counts)
    if off[-1] > CHUNK // 4 and n > 1:   # a block of links at a time, as each line's shape is made twice over (P5-T1la)
        parts = []
        a = 0
        while a < n:
            b = max(int(np.searchsorted(off, off[a] + CHUNK // 4, side="right")) - 1, a + 1)
            parts.append(_simplify(x[off[a]:off[b]], y[off[a]:off[b]], counts[a:b], tol_m))
            a = b
        return tuple(np.concatenate([p[i] for p in parts]) for i in range(3))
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
    off = net.offsets(net.shape_count)   # once, not for every link: England has millions (P5-T1la)
    lines = [shapely.LineString(np.stack([net.shape_x[off[k]:off[k + 1]], net.shape_y[off[k]:off[k + 1]]],
                                         axis=1) / SCALE) for k in missing.tolist()]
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


def ways_with(ways: Ways, keep_ids: np.ndarray) -> Ways:
    """Only the ways whose numbers are in keep_ids, in the same order, each with its points."""
    keep = np.isin(ways.ids, keep_ids)
    counts = np.diff(ways.offsets)
    offsets = np.zeros(int(keep.sum()) + 1, dtype=np.intp)
    np.cumsum(counts[keep], out=offsets[1:])
    points = np.repeat(keep, counts.astype(np.intp))
    return Ways(ways.ids[keep], [t for t, k in zip(ways.tags, keep.tolist()) if k], offsets,
                ways.x[points], ways.y[points])


def only_featured(net: Network, ways: Ways, rules: dict, settings: dict, way_feature, network_type: str,
                  records: list[dict], geoms: list, within_m: float) -> tuple[Network, Ways, int, int]:
    """With the setting only_with_feature (the world pack's rivers, DP289): only the ways of links that have a feature
    of the pack, by their ways or by nearness, the network built again from them, so a junction where a dropped
    stream joined is no junction now and the river is one link through it. Returns the network, the ways kept, the
    links given a feature by nearness and the links dropped."""
    by_near = features_by_nearness(net, records, geoms, within_m)
    if not rules.get("only_with_feature"):
        return net, ways, by_near, 0
    featured = net.link_feature >= 0
    dropped = int(net.links - np.count_nonzero(featured))
    if not dropped:
        return net, ways, by_near, 0
    kept_ways = net.way_ids[np.repeat(featured, net.way_count.astype(np.intp))]
    ways = ways_with(ways, kept_ways)
    net = build_network(ways, rules, settings, way_feature, network_type)
    by_near = features_by_nearness(net, records, geoms, within_m)
    return net, ways, by_near, dropped


def _metres_between(point, geom) -> float:
    c = math.cos(math.radians(point.y))
    near = shapely.shortest_line(point, geom).coords
    (x1, y1), (x2, y2) = near[0], near[-1]
    return math.hypot((x2 - x1) * c, y2 - y1) * METRES_PER_DEGREE


# Awkward places (P5-T1d) ----------------------------------------------------------------------------------------

def _metres_xy(x, y) -> tuple[np.ndarray, np.ndarray]:
    """Positions in ten-millionths of a degree as metres east and north, each longitude scaled at its own latitude,
    as the shapes are simplified: true to a few centimetres over the 120 metres of a roundabout."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    return x * np.cos(np.radians(y / SCALE)) / SCALE * METRES_PER_DEGREE, y / SCALE * METRES_PER_DEGREE


def _from_metres(fx: float, fy: float) -> tuple[int, int]:
    y = fy / METRES_PER_DEGREE * SCALE
    return int(round(fx / METRES_PER_DEGREE * SCALE / math.cos(math.radians(y / SCALE)))), int(round(y))


def _metres_between_xy(x1, y1, x2, y2) -> np.ndarray:
    """Metres between positions in ten-millionths of a degree, on the ellipsoid's local radii, as _bearing_between."""
    lat = np.radians((np.asarray(y1) + np.asarray(y2)) / 2 / SCALE)
    w = np.sqrt(1 - _E2 * np.sin(lat) ** 2)
    dx = np.radians((np.asarray(x2) - np.asarray(x1)) / SCALE) * _A / w * np.cos(lat)
    dy = np.radians((np.asarray(y2) - np.asarray(y1)) / SCALE) * _A * (1 - _E2) / w ** 3
    return np.hypot(dx, dy)


def _link_lines_m(net: Network) -> np.ndarray:
    """Every link's simplified shape as a line in metres (_metres_xy)."""
    fx, fy = _metres_xy(net.shape_x, net.shape_y)
    which = np.repeat(np.arange(net.links, dtype=np.intp), net.shape_count)
    return shapely.linestrings(np.stack([fx, fy], axis=1), indices=which)


def _looker(net: Network):
    """A junction's signed links, from offsets worked out once, not on every call as Network.links_at does."""
    off = net.offsets(net.junction_count)
    links = net.junction_links

    def at(j: int) -> list[int]:
        return links[off[j - 1]:off[j]].tolist()
    return at


def _at(net: Network, j: int) -> list[float]:
    """A junction's position (numbered from 1) in degrees, for the report."""
    return [int(net.junction_x[j - 1]) / SCALE, int(net.junction_y[j - 1]) / SCALE]


class _Groups:
    """Junctions joined into groups (union-find), each group's members kept so its size can be checked."""

    def __init__(self):
        self.parent: dict[int, int] = {}
        self.members: dict[int, list[int]] = {}

    def find(self, a: int) -> int:
        self.parent.setdefault(a, a)
        self.members.setdefault(a, [a])
        while self.parent[a] != a:
            self.parent[a] = self.parent[self.parent[a]]
            a = self.parent[a]
        return a

    def join(self, a: int, b: int) -> int:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return ra
        if rb < ra:
            ra, rb = rb, ra
        self.parent[rb] = ra
        self.members[ra] += self.members.pop(rb)
        return ra

    def groups(self) -> list[list[int]]:
        return sorted(sorted(m) for r, m in self.members.items() if self.find(r) == r)


@dataclass
class _Place:
    """Where a junction ends up after tidying: a new position and kind for a merged junction or a roundabout, and for
    a roundabout its links in the order the traffic goes, as (link index, True where the link starts there)."""
    x: int
    y: int
    kind: int
    order: list[tuple[int, bool]] | None = None
    anticlockwise: bool = False


def _travel(net: Network, k: int) -> tuple[int, int]:
    """The junctions a one-way link is travelled from and to."""
    s, e = int(net.link_start[k]), int(net.link_end[k])
    return (e, s) if net.link_flags[k] & ONE_WAY_BACKWARDS else (s, e)


def _roundabouts(net: Network, settings: dict, lines_m, look, report: dict) -> tuple[dict[int, _Place], set[int]]:
    """Each roundabout made one junction at its ring's middle (design 5.3): the ways with junction=roundabout or
    circular that join into one ring, travelled one way, no more than roundabout_m across. Returns the place of each
    ring junction and the ring links to drop. A larger ring, or one that does not close, is kept and listed."""
    limit = float(settings.get("roundabout_m", 120))
    ring = np.flatnonzero(net.link_flags & ROUNDABOUT)
    groups = _Groups()
    for k in ring.tolist():
        groups.join(int(net.link_start[k]), int(net.link_end[k]))
    by_group: dict[int, list[int]] = defaultdict(list)
    for k in ring.tolist():
        by_group[groups.find(int(net.link_start[k]))].append(k)
    places: dict[int, _Place] = {}
    dropped: set[int] = set()
    for root in sorted(by_group):
        links = by_group[root]
        in_ring = set(links)
        nxt: dict[int, int] = {}
        arrivals: dict[int, int] = defaultdict(int)
        for k in links:
            a, b = _travel(net, k)
            if a in nxt:
                nxt[a] = -1
            else:
                nxt[a] = k
            arrivals[b] += 1
        joins = set(groups.members[root])
        names = sorted({_link_words(net, abs(s)) for j in joins for s in look(j) if abs(s) - 1 not in in_ring})
        where = _at(net, min(joins))
        if any(nxt.get(j, -1) < 0 or arrivals[j] != 1 for j in joins):
            report["roundabouts_not_closed"].append({"at": where, "roads": names, "links": len(links)})
            continue
        # Round the ring in the direction of the traffic, from its lowest junction.
        first = min(joins)
        seq, j = [], first
        while True:
            k = nxt[j]
            seq.append((j, k))
            j = _travel(net, k)[1]
            if j == first:
                break
        if len(seq) != len(links):   # two rings that share a junction: not one simple ring
            report["roundabouts_not_closed"].append({"at": where, "roads": names, "links": len(links)})
            continue
        pts = []
        for _j, k in seq:
            c = np.asarray(shapely.get_coordinates(lines_m[k]))
            if _travel(net, k)[0] != net.link_start[k]:
                c = c[::-1]
            pts.append(c[:-1])
        pts = np.concatenate(pts)
        across = 2 * float(shapely.minimum_bounding_radius(shapely.multipoints(pts)))
        if len(pts) < 3 or across > limit:
            report["large_rings_kept"].append({"at": where, "roads": names, "metres_across": round(across, 1)})
            continue
        poly = shapely.Polygon(pts)
        middle = poly.centroid if poly.is_valid and poly.area > 0 else shapely.multipoints(pts).centroid
        cx, cy = _from_metres(middle.x, middle.y)
        clockwise = not shapely.is_ccw(shapely.LinearRing(pts))
        # Its links in the order the traffic meets them: round the ring, and at each ring junction from the one
        # nearest behind the traffic, turning the way the ring turns.
        order: list[tuple[int, bool]] = []
        for j, _k in seq:
            k_in = next(k for k in links if _travel(net, k)[1] == j)
            arrive = (net.link_arrive[k_in] / 10 if not net.link_flags[k_in] & ONE_WAY_BACKWARDS
                      else (net.link_leave[k_in] / 10 + 180) % 360)
            back = (arrive + 180) % 360
            here = []
            for s in look(j):
                k = abs(s) - 1
                if k in in_ring:
                    continue
                out = net.link_leave[k] / 10 if s > 0 else (net.link_arrive[k] / 10 + 180) % 360
                turn = (out - back) % 360 if clockwise else (back - out) % 360
                here.append((turn, k, s > 0))
            order += [(k, starts) for _t, k, starts in sorted(here)]
        if order:   # the list starts with the link nearest north of the middle, on either side, so the start does not
            # hang on the middle being a few millimetres east or west of a link due north
            jx = np.array([net.junction_x[(net.link_start if s else net.link_end)[k] - 1] for k, s in order])
            jy = np.array([net.junction_y[(net.link_start if s else net.link_end)[k] - 1] for k, s in order])
            ex, ey = _metres_xy(jx, jy)
            mx, my = _metres_xy(cx, cy)
            north = _bearing(ex - mx, ey - my)
            top = int(np.argmin(np.round(np.minimum(north, 360 - north), 3)))
            order = order[top:] + order[:top]
        place = _Place(cx, cy, ROUNDABOUT_J, order)
        for j in joins:
            places[j] = place
        dropped.update(links)
        report["roundabouts"].append({
            "at": [cx / SCALE, cy / SCALE], "metres_across": round(across, 1),
            "exits": [_link_words(net, k + 1) for k, _s in order], "ring_links": len(links),
            "traffic_goes": "clockwise" if clockwise else "anticlockwise"})
    return places, dropped


def _pairs(net: Network, settings: dict, lines_m, report: dict, one_way_test: bool = True) -> np.ndarray:
    """The two carriageways of a dual carriageway paired (design 5.2): both one way, in opposite directions, with the
    same name or number, and at least pair_share of the shorter's length within pair_m of the other. Each link records
    its best partner (the largest share, then the nearest): an array of link indexes, -1 for none. Without the one-way
    test, the two tracks of a railway line are paired the same way, whichever way each is drawn (design 5.5)."""
    pair_m = float(settings.get("pair_m", 40))
    share_min = float(settings.get("pair_share", 0.8))
    partner = np.full(net.links, -1, dtype=np.int64)
    directed = (net.link_flags & (ONE_WAY_FORWARDS | ONE_WAY_BACKWARDS)).astype(bool) if one_way_test else \
        np.ones(net.links, dtype=bool)
    one = np.flatnonzero(directed & ~(net.link_flags & ROUNDABOUT).astype(bool)
                         & ((net.link_name >= 0) | (net.link_ref >= 0)) & (net.link_start != net.link_end))
    if len(one) < 2:
        return partner
    left, right = shapely.STRtree(lines_m[one]).query(lines_m[one], predicate="dwithin", distance=pair_m)
    keep = left < right
    a, b = one[left[keep]], one[right[keep]]
    named = ((net.link_name[a] >= 0) & (net.link_name[a] == net.link_name[b])) | \
            ((net.link_ref[a] >= 0) & (net.link_ref[a] == net.link_ref[b]))
    # A slip road, which OpenStreetMap often numbers as its motorway, is never a carriageway of it (P5-T13e).
    slip = (net.link_flags & SLIP).astype(bool)
    named &= slip[a] == slip[b]
    a, b = a[named], b[named]
    if not len(a):
        return partner

    def heading(k):
        c0 = shapely.get_coordinates(shapely.get_point(lines_m[k], 0))
        c1 = shapely.get_coordinates(shapely.get_point(lines_m[k], -1))
        d = c1 - c0
        back = (net.link_flags[k] & ONE_WAY_BACKWARDS).astype(bool)
        d[back] = -d[back]
        return d

    if one_way_test:
        ha, hb = heading(a), heading(b)
        opposite = (ha * hb).sum(axis=1) < 0
        a, b = a[opposite], b[opposite]
        if not len(a):
            return partner
    la, lb = shapely.length(lines_m[a]), shapely.length(lines_m[b])
    short = np.where(la <= lb, a, b)
    long_ = np.where(la <= lb, b, a)
    inside = shapely.length(shapely.intersection(lines_m[short], shapely.buffer(lines_m[long_], pair_m)))
    short_len = np.maximum(shapely.length(lines_m[short]), 1e-9)
    share = inside / short_len
    # Side by side, not end to end: the shorter's two ends, put onto the longer, are as far apart along it as the
    # share asks, so a short piece beyond the longer's end, or across it, is not its partner.
    along = np.abs(shapely.line_locate_point(lines_m[long_], shapely.get_point(lines_m[short], 0))
                   - shapely.line_locate_point(lines_m[long_], shapely.get_point(lines_m[short], -1)))
    apart = shapely.hausdorff_distance(lines_m[short], lines_m[long_])
    good = (share >= share_min) & (along >= share_min * short_len)
    best: dict[int, tuple] = {}
    for x, y, s, d in zip(a[good].tolist(), b[good].tolist(), share[good].tolist(), apart[good].tolist()):
        for me, other in ((x, y), (y, x)):
            cand = (-round(s, 6), round(d, 3), other)
            if me not in best or cand < best[me]:
                best[me] = cand
    for me, (_s, _d, other) in best.items():
        partner[me] = other
    for me in sorted(best):
        other = int(partner[me])
        if me < other or partner[other] != me:
            mid = shapely.line_interpolate_point(lines_m[me], 0.5, normalized=True)
            mx, my = _from_metres(mid.x, mid.y)
            report["pairs"].append({"at": [mx / SCALE, my / SCALE], "road": _link_words(net, me + 1),
                                    "metres": [round(float(net.link_length_dm[me]) / 10, 1),
                                               round(float(net.link_length_dm[other]) / 10, 1)],
                                    "share": round(-best[me][0], 3), "metres_apart": best[me][1]})
    return partner


def _merges(net: Network, settings: dict, partner: np.ndarray, taken: dict[int, _Place], look,
            report: dict) -> tuple[dict[int, _Place], set[int]]:
    """Junctions joined by a link shorter than merge_m made one, at the middle of their positions (design 5.1); and
    the two ends of a link up to pair_m long that runs only between the two carriageways of one pair (design 5.2). A
    dead end, a name change point and a roundabout are never merged, and a merged junction is no more than group_m
    across: where a link would make it larger, it is not merged, and the place is listed."""
    merge_m = float(settings.get("merge_m", 20))
    pair_m = float(settings.get("pair_m", 40))
    group_m = float(settings.get("group_m", 50))
    length = net.link_length_dm / 10
    plain = (net.junction_kind == JUNCTION)
    start, end = net.link_start.astype(np.intp), net.link_end.astype(np.intp)
    usable = plain[start - 1] & plain[end - 1] & (start != end)
    gone = np.zeros(net.junctions + 1, dtype=bool)
    gone[sorted(taken)] = True
    usable &= ~gone[start] & ~gone[end]
    short = usable & (length < merge_m)
    # Links between the two carriageways of a pair: one end at a link, the other at its partner.
    across = np.zeros(net.links, dtype=bool)
    maybe = np.flatnonzero(usable & ~short & (length <= pair_m) & (partner < 0))
    for k in maybe.tolist():
        at_start = {abs(s) - 1 for s in look(int(start[k]))} - {k}
        at_end = {abs(s) - 1 for s in look(int(end[k]))} - {k}
        if any(partner[p] >= 0 and int(partner[p]) in at_end for p in at_start):
            across[k] = True
    cands = np.flatnonzero(short | across)
    cands = cands[np.lexsort((cands, length[cands]))]
    groups = _Groups()
    fx, fy = _metres_xy(net.junction_x, net.junction_y)
    for k in cands.tolist():
        a, b = int(start[k]), int(end[k])
        ra, rb = groups.find(a), groups.find(b)
        if ra == rb:
            continue
        ma, mb = np.array(groups.members[ra]) - 1, np.array(groups.members[rb]) - 1
        widest = float(np.hypot(fx[ma][:, None] - fx[mb][None, :], fy[ma][:, None] - fy[mb][None, :]).max())
        if widest > group_m:
            report["merges_stopped"].append({"at": _at(net, a), "link": _link_words(net, k + 1),
                                             "metres": round(float(length[k]), 1),
                                             "metres_across": round(widest, 1)})
            continue
        groups.join(a, b)
    places: dict[int, _Place] = {}
    dropped: set[int] = set()
    for members in groups.groups():
        if len(members) < 2:
            continue
        m = np.array(members) - 1
        x = int(np.round(net.junction_x[m].astype(np.float64).mean()))
        y = int(np.round(net.junction_y[m].astype(np.float64).mean()))
        mine = set(members)
        inner = sorted({abs(s) - 1 for j in members for s in look(j)
                        if net.link_start[abs(s) - 1] in mine and net.link_end[abs(s) - 1] in mine
                        and length[abs(s) - 1] <= group_m})
        dropped.update(inner)
        place = _Place(x, y, MERGED)
        for j in members:
            places[j] = place
        roads = sorted({_link_words(net, abs(s)) for j in members for s in look(j)
                        if abs(s) - 1 not in inner})
        report["merged_junctions"].append({
            "at": [x / SCALE, y / SCALE], "junctions": len(members), "roads": roads,
            "links_dropped": [{"road": _link_words(net, k + 1), "metres": round(float(length[k]), 1)}
                              for k in inner]})
    return places, dropped


def _minis(net: Network, minis: list[tuple[int, int, bool]], taken: dict[int, _Place], look,
           report: dict) -> dict[int, _Place]:
    """A highway=mini_roundabout point at a junction makes it a mini roundabout (design 5.3), its links clockwise
    where traffic keeps left and anticlockwise where it keeps right. minis: (x, y, keeps left)."""
    if not minis or not net.junctions:
        return {}
    keys = point_key(net.junction_x, net.junction_y)
    order = np.argsort(keys)
    places = {}
    for x, y, left in sorted(minis):
        k = int(point_key(np.array([x]), np.array([y]))[0])
        i = int(np.searchsorted(keys[order], k))
        if i >= len(order) or keys[order[i]] != k:
            continue
        j = int(order[i]) + 1
        if j in taken or net.junction_kind[j - 1] != JUNCTION:
            continue
        places[j] = _Place(x, y, MINI, None, anticlockwise=not left)
        roads = sorted(_link_words(net, abs(s)) for s in look(j))
        report["mini_roundabouts"].append({"at": _at(net, j), "roads": roads,
                                           "traffic_goes": "clockwise" if left else "anticlockwise"})
    return places


def tidy(net: Network, settings: dict, minis: list[tuple[int, int, bool]] = (),
         network_type: str = "roads") -> tuple[Network, dict]:
    """The awkward places tidied by general rules (design 5.1 to 5.3): roundabouts made one junction, the two sides of
    a dual carriageway paired, junctions within merge_m merged, and mini roundabouts marked. Returns the new network,
    renumbered as build_network numbers it, and the lists for network.json (design 5.7). The railways are tidied the
    same way, their two tracks paired without the one-way test (design 5.5); they have no roundabouts."""
    report: dict = {k: [] for k in ("roundabouts", "roundabouts_not_closed", "large_rings_kept", "pairs",
                                    "merged_junctions", "merges_stopped", "mini_roundabouts")}
    if not net.links:
        return net, report
    lines_m = _link_lines_m(net)
    look = _looker(net)
    places, dropped = _roundabouts(net, settings, lines_m, look, report)
    partner = _pairs(net, settings, lines_m, report, one_way_test=network_type == "roads")
    del lines_m   # every link's line: about 2.5 GB on England, not needed by the merges and the rebuild (P5-T1la)
    merged, more = _merges(net, settings, partner, places, look, report)
    places.update(merged)
    dropped |= more
    places.update(_minis(net, list(minis), places, look, report))
    return _rebuild(net, places, dropped, partner), report


def _rebuild(net: Network, places: dict[int, _Place], dropped: set[int], partner: np.ndarray) -> Network:
    """The network again with the ring and short links dropped, each junction moved to its place, the links' shapes
    and lengths carried on to their junction's new position in a straight line, and everything numbered afresh."""
    n = net.links
    keep = np.ones(n, dtype=bool)
    keep[sorted(dropped)] = False
    kept = np.flatnonzero(keep)
    new_link = np.zeros(n + 1, dtype=np.int64)     # old link number -> new, 0 for dropped
    new_link[kept + 1] = np.arange(1, len(kept) + 1)

    # Each old junction's place: its own, or the place it was given. Places that share one _Place object are one.
    px = net.junction_x.astype(np.int64).copy()
    py = net.junction_y.astype(np.int64).copy()
    pkind = net.junction_kind.copy()
    place_of = np.arange(1, net.junctions + 1, dtype=np.int64)
    first_of: dict[int, int] = {}
    for j in sorted(places):
        p = places[j]
        rep = first_of.setdefault(id(p), j)
        place_of[j - 1] = rep
        px[j - 1], py[j - 1], pkind[j - 1] = p.x, p.y, p.kind
    s_place = place_of[net.link_start[kept].astype(np.intp) - 1]
    e_place = place_of[net.link_end[kept].astype(np.intp) - 1]
    used = np.unique(np.concatenate([s_place, e_place]))
    order = np.lexsort((used, point_key(px[used - 1], py[used - 1])))
    used = used[order]
    number = np.zeros(net.junctions + 1, dtype=np.int64)
    number[used] = np.arange(1, len(used) + 1)
    new_start, new_end = number[s_place], number[e_place]

    # Shapes carried on to the new positions.
    off = net.offsets(net.shape_count)
    old_s, old_e = net.link_start[kept].astype(np.intp) - 1, net.link_end[kept].astype(np.intp) - 1
    sx, sy = px[s_place - 1], py[s_place - 1]
    ex, ey = px[e_place - 1], py[e_place - 1]
    pre = (sx != net.junction_x[old_s]) | (sy != net.junction_y[old_s])
    post = (ex != net.junction_x[old_e]) | (ey != net.junction_y[old_e])
    cnt = net.shape_count[kept].astype(np.intp)
    new_cnt = cnt + pre + post
    base = _offsets(new_cnt)[:-1]
    total = int(new_cnt.sum())
    shape_x = np.zeros(total, dtype=np.int32)
    shape_y = np.zeros(total, dtype=np.int32)
    src = np.repeat(off[kept], cnt) + (np.arange(int(cnt.sum()), dtype=np.intp) - np.repeat(_offsets(cnt)[:-1], cnt))
    dst = np.repeat(base + pre, cnt) + (np.arange(int(cnt.sum()), dtype=np.intp) - np.repeat(_offsets(cnt)[:-1], cnt))
    shape_x[dst], shape_y[dst] = net.shape_x[src], net.shape_y[src]
    shape_x[base[pre]], shape_y[base[pre]] = sx[pre], sy[pre]
    last = base + new_cnt - 1
    shape_x[last[post]], shape_y[last[post]] = ex[post], ey[post]
    extra = np.where(pre, _metres_between_xy(sx, sy, net.junction_x[old_s], net.junction_y[old_s]), 0.0) + \
        np.where(post, _metres_between_xy(ex, ey, net.junction_x[old_e], net.junction_y[old_e]), 0.0)
    length_dm = (net.link_length_dm[kept] + np.round(extra * 10)).astype(np.uint32)

    # Each junction's links: a roundabout's in the order the traffic goes, the others clockwise (a mini roundabout
    # where traffic keeps right anticlockwise) of their bearing leaving it.
    nums = np.arange(1, len(kept) + 1, dtype=np.int64)
    at = np.concatenate([new_start, new_end])
    signed = np.concatenate([nums, -nums])
    leave, arrive = net.link_leave[kept].astype(np.int64), net.link_arrive[kept].astype(np.int64)
    sort_key = np.concatenate([leave, (arrive + 1800) % 3600]).astype(np.int64)
    rank: dict[tuple[int, int], int] = {}
    for j, p in places.items():
        if p.order is not None and first_of[id(p)] == j:
            for r, (k, starts) in enumerate(p.order):
                if new_link[k + 1]:
                    rank[(int(new_link[k + 1]), 1 if starts else -1)] = r
        elif p.anticlockwise:
            jj = int(number[j])
            hit = np.flatnonzero(at == jj)
            sort_key[hit] = (3600 - sort_key[hit]) % 3600
    for (lk, sign), r in rank.items():
        sort_key[lk - 1 if sign > 0 else len(kept) + lk - 1] = r
    order = np.lexsort((np.abs(signed), signed < 0, sort_key, at))
    j_links = signed[order].astype(np.int32)
    j_count = np.bincount(at - 1, minlength=len(used)).astype(np.int32)

    p_old = partner[kept]
    p_new = np.where(p_old >= 0, new_link[np.maximum(p_old, 0) + 1], 0).astype(np.int32)
    way_ids = net.way_ids[np.repeat(keep, net.way_count.astype(np.intp))]   # the kept links' ways, in order
    return Network(
        junction_x=px[used - 1].astype(np.int32), junction_y=py[used - 1].astype(np.int32),
        junction_kind=pkind[used - 1].astype(np.uint8), junction_count=j_count, junction_links=j_links,
        link_start=new_start.astype(np.int32), link_end=new_end.astype(np.int32),
        link_name=net.link_name[kept], link_ref=net.link_ref[kept], link_kind=net.link_kind[kept],
        link_class=net.link_class[kept], link_flags=net.link_flags[kept], link_feature=net.link_feature[kept],
        link_length_dm=length_dm, link_leave=net.link_leave[kept], link_arrive=net.link_arrive[kept],
        link_partner=p_new, shape_count=new_cnt.astype(np.int32), shape_x=shape_x, shape_y=shape_y,
        way_count=net.way_count[kept], way_ids=way_ids.astype(np.int64),
        names=list(net.names), kinds=list(net.kinds), feature_ids=list(net.feature_ids), rings=net.rings,
        link_to=net.link_to[kept])


def country_codes(areas: Path | None) -> dict[str, str]:
    """Each country's ISO 3166-1 code, by its identifier, from the osm-areas stage's records: the join stage does not
    carry the code on, so the countries layer of the stages after it has none (P5-T13a)."""
    if areas is None or not (Path(areas) / "features.json").is_file():
        return {}
    return {r["id"]: r["iso"] for r in json_items(Path(areas) / "features.json", "records")
            if r.get("level") == 2 and r.get("iso")}


def mini_roundabouts(point_r: list, previous: Path, cfg: dict, areas: Path | None = None) -> list[tuple[int, int, bool]]:
    """Each highway=mini_roundabout point read, as (x, y, keeps left): keeping left where it is in a country of the
    pack's countries layer whose code is in keep_left. The code is the record's own, or else the osm-areas stage's,
    in areas, as the countries layer after the join stage has none: before P5-T13a every mini roundabout was taken
    to keep right, in Britain too. A territory the build cuts out of its country, such as Hong Kong, has no code in
    either, so those that keep left are in keep_left_areas by identifier (P6-T80)."""
    found = [g for r, g in point_r if r.get("highway") == "mini_roundabout" and g.geom_type == "Point"]
    if not found:
        return []
    left, left_areas = set(cfg.get("keep_left") or []), set(cfg.get("keep_left_areas") or [])
    codes = country_codes(areas)
    rec, geo = load_layers(Path(previous), {"countries"})
    mine = [g for r, g in zip(rec, geo) if (r.get("iso") or codes.get(r.get("id")) or "") in left
            or str(r.get("id")).removeprefix("part:") in left_areas]
    tree = shapely.STRtree(np.array(mine, dtype=object)) if mine else None
    out = []
    for g in found:
        keeps = bool(tree is not None and len(tree.query(g, predicate="intersects")))
        out.append((int(round(g.x * SCALE)), int(round(g.y * SCALE)), keeps))
    return out


# Motorway junctions and roads left out (P5-T13d, P5-T13e) -------------------------------------------------------

JUNCTION_POINT_M = 30.0   # a motorway junction's point gives its number to a junction with a slip road this near


def _word(net: Network, words: dict[str, int], w: str) -> int:
    if not w:
        return -1
    if w not in words:
        words[w] = len(net.names)
        net.names.append(w)
    return words[w]


def motorway_junctions(net: Network, point_r: list, within_m: float = JUNCTION_POINT_M) -> tuple[Network, int]:
    """Each motorway junction's point (highway=motorway_junction) gives its number (ref) and name to the junction
    of the network at it (P5-T13e, DP293): the junction at the same point, where the off-slip leaves the motorway, or
    else the nearest junction within within_m where a slip road meets, as a merged junction is moved. A slip road
    leaving that junction with the traffic and with no destinations of its own takes the point's exit_to, such as
    "B4245 Magor". Returns the network and how many junctions were given a number or a name."""
    found = []
    for r, g in point_r:
        if r.get("highway") != "motorway_junction" or g.geom_type != "Point":
            continue
        ref, name, exit_to = (r.get("ref") or "").strip(), name_of(r), slip_to({"destination": r.get("exit_to")})
        if ref or name or exit_to:
            found.append((int(round(g.x * SCALE)), int(round(g.y * SCALE)), ref, name, exit_to))
    if not found or not net.junctions:
        return net, 0
    by_key = {int(k): j for j, k in enumerate(point_key(net.junction_x, net.junction_y).tolist())}
    slip = (net.link_flags & SLIP).astype(bool)
    at_slip = np.zeros(net.junctions, dtype=bool)
    at_slip[net.link_start[slip] - 1] = True
    at_slip[net.link_end[slip] - 1] = True
    cand = np.flatnonzero(at_slip)
    grid = 3_000   # in ten-millionths of a degree, about 33 metres north to south
    cells: dict[tuple[int, int], list[int]] = defaultdict(list)
    for j in cand.tolist():
        cells[(int(net.junction_x[j]) // grid, int(net.junction_y[j]) // grid)].append(j)
    ref_col, name_col, to_col = net.junction_ref.copy(), net.junction_name.copy(), net.link_to.copy()
    words = {w: i for i, w in enumerate(net.names)}
    off = net.offsets(net.junction_count)
    given = 0
    for x, y, ref, name, exit_to in sorted(found):
        j = by_key.get(int(point_key(np.array([x]), np.array([y]))[0]))
        if j is None:
            near = [k for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                    for k in cells.get((x // grid + dx, y // grid + dy), ())]
            if near:
                ks = np.array(near, dtype=np.intp)
                d = _metres_between_xy(np.full(len(ks), x), np.full(len(ks), y), net.junction_x[ks], net.junction_y[ks])
                best = int(np.argmin(d))
                if d[best] <= within_m:
                    j = int(ks[best])
        if j is None or ref_col[j] >= 0 or name_col[j] >= 0:
            continue
        if exit_to:
            for signed in net.junction_links[off[j]:off[j + 1]].tolist():
                k = abs(signed) - 1
                fl = int(net.link_flags[k])
                leaves = (fl & ONE_WAY_FORWARDS and signed > 0) or (fl & ONE_WAY_BACKWARDS and signed < 0)
                if fl & SLIP and leaves and to_col[k] < 0:
                    to_col[k] = _word(net, words, exit_to)
        if ref or name:
            ref_col[j], name_col[j] = _word(net, words, ref), _word(net, words, name)
            given += 1
    return replace(net, junction_ref=ref_col, junction_name=name_col, link_to=to_col), given


def left_out_points(point_r: list) -> tuple[np.ndarray, dict[int, str]]:
    """The points where a slip road meets a road the network leaves out, as read with cut_at_left_out_roads (the
    world pack, P5-T13d): their identifiers, for build_network's cut_at, and the left-out road's name or number by
    identifier ("" for none)."""
    out: dict[int, str] = {}
    for r, g in point_r:
        if "left_out" in r and g.geom_type == "Point":
            k = int(point_key(np.array([int(round(g.x * SCALE))]), np.array([int(round(g.y * SCALE))]))[0])
            out[k] = out.get(k) or r["left_out"]
    return np.array(sorted(out), dtype=np.int64), out


def mark_left_out(net: Network, roads: dict[int, str]) -> tuple[Network, int]:
    """Each junction at a point where a slip road meets a road left out, that is a dead end or joins only two links
    (an off-slip and an on-slip that meet only at the junction's own road), is of kind "road left out", named by
    that road (P5-T13d). Where three or more links meet, it stays a junction, as there is a choice there."""
    if not roads or not net.junctions:
        return net, 0
    keys = point_key(net.junction_x, net.junction_y)
    hit = np.isin(keys, np.array(sorted(roads), dtype=np.int64)) & \
        np.isin(net.junction_kind, [DEAD_END, NAME_CHANGE])
    kind, name_col = net.junction_kind.copy(), net.junction_name.copy()
    words = {w: i for i, w in enumerate(net.names)}
    for j in np.flatnonzero(hit).tolist():
        kind[j] = LEFT_OUT
        name_col[j] = _word(net, words, roads.get(int(keys[j]), ""))
    return replace(net, junction_kind=kind, junction_name=name_col), int(np.count_nonzero(hit))


# Stop points (P5-T1e) -------------------------------------------------------------------------------------------

# Which stop points each network type holds: those found as a point of one of its ways, and those put on its nearest
# link within a distance, as a bus stop is drawn beside the road (design 5.4). Bridges and tunnels come from its ways'
# tags on every network type.
ON_A_WAY = {"roads": (CROSSING, LEVEL_CROSSING), "railways": (LEVEL_CROSSING,)}
NEAREST = {"roads": (BUS_STOP,), "railways": (STATION,)}


def _marked(value) -> bool:
    return bool(value) and str(value).strip().lower() not in ("no", "false", "0")


def point_category(tags: dict) -> int | None:
    """The stop point category of a tagged point read, or None (a turning circle, a mini roundabout, crossing=no)."""
    if tags.get("railway") in ("level_crossing", "crossing"):
        return LEVEL_CROSSING
    if tags.get("highway") == "bus_stop":
        return BUS_STOP
    if tags.get("highway") == "crossing" and tags.get("crossing") != "no":
        return CROSSING
    if tags.get("railway") in ("station", "halt") or tags.get("public_transport") == "station":
        return STATION
    return None


def section_category(tags: dict, stops: dict) -> int | None:
    """BRIDGE, TUNNEL or CULVERT (tunnel=culvert) for a way marked as one, unless its value is left out
    (tunnel=building_passage), else None."""
    if _marked(tags.get("bridge")) and tags["bridge"] not in (stops.get("bridge_left_out") or ()):
        return BRIDGE
    if _marked(tags.get("tunnel")) and tags["tunnel"] not in (stops.get("tunnel_left_out") or ()):
        return CULVERT if tags["tunnel"] == "culvert" else TUNNEL
    return None


def crossing_words(tags: dict, stops: dict) -> str:
    """A pedestrian crossing's words: the first of its crossing tags given, such as crossing_ref=zebra or
    crossing=traffic_signals, as OpenStreetMap writes it; the core says it in its own words (P5-T3b)."""
    return next(((tags.get(k) or "").strip() for k in stops.get("crossing_words") or () if (tags.get(k) or "").strip()),
                "")


def _mercator(x, y) -> tuple[np.ndarray, np.ndarray]:
    """Positions in ten-millionths of a degree on the Mercator projection, in units that are metres at the equator and
    1 / cos(latitude) of a metre elsewhere. It does not skew, as scaling each longitude by its own latitude does, so a
    point 150 metres beside a line is put onto it at the right place anywhere on Earth; a distance in it is turned to
    metres by the cosine of its latitude (_metres_at)."""
    lon = np.asarray(x, dtype=np.float64) / SCALE
    lat = np.radians(np.asarray(y, dtype=np.float64) / SCALE)
    return lon * METRES_PER_DEGREE, np.degrees(np.log(np.tan(np.pi / 4 + lat / 2))) * METRES_PER_DEGREE


def _metres_at(units, y) -> np.ndarray:
    """Mercator units (_mercator) at latitude y (ten-millionths of a degree) as metres."""
    return np.asarray(units) * np.cos(np.radians(np.asarray(y, dtype=np.float64) / SCALE))


class _Crossings:
    """The line-crossings stage's points (crossings.json) of the kinds stop points are named from: for each feature
    and kind, where it is crossed and what by, so a bridge on a road's feature can say what it goes over."""

    def __init__(self, crossings: list[dict], feature_of: dict[str, str]):
        self.at: dict[tuple[str, str], list[tuple[float, float, str]]] = defaultdict(list)
        self.under: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
        for c in crossings:
            kind = c.get("kind")
            if kind not in ("bridge", "tunnel", "culvert", "level crossing") or c.get("relation") != "crosses":
                continue
            a, b = feature_of.get(c["a"], c["a"]), feature_of.get(c["b"], c["b"])
            by = feature_of.get(c["by"], c["by"]) if c.get("by") else None
            fx, fy = _mercator(c["at"][0] * SCALE, c["at"][1] * SCALE)
            for me, other in ((a, b), (b, a)):
                # On a bridge or in a tunnel, only the feature on it or in it is crossed by the other.
                if kind == "level crossing" or by == me:
                    self.at[(me, kind)].append((float(fx), float(fy), other))
                elif kind == "bridge" and by == other:
                    # The feature under a bridge, a waterway, has the bridge as a stop point (P5-T1f, design 5.4).
                    self.under[me].append((float(fx), float(fy), other))

    def other(self, fid: str | None, kind: str, x: float, y: float, lat: float, within_m: float) -> str | None:
        """The feature that crosses fid nearest (x, y) in Mercator units at latitude lat (ten-millionths of a degree),
        within within_m metres, or None."""
        best = None
        for cx, cy, other in self.at.get((fid, kind), ()) if fid else ():
            d = float(_metres_at(math.hypot(cx - x, cy - y), lat))
            if d <= within_m and (best is None or (d, other) < best):
                best = (d, other)
        return None if best is None else best[1]


def stop_points(net: Network, network_type: str, ways: Ways, points: list, settings: dict,
                crossings: list[dict] = (), feature_of: dict[str, str] | None = None,
                feature_names: dict[str, str] | None = None) -> tuple[Network, dict]:
    """The stop points of a network type, each on a link at its distance along it from the link's start (design 5.4):

    * a pedestrian crossing (on a road or service link) or a level crossing: a point of one of the link's ways;
    * a bus stop on the nearest road or service link within bus_stop_m, a station on the nearest railway link within
      station_m, as they are drawn beside the line;
    * a bridge or tunnel: the stretch of a link whose ways are marked bridge or tunnel, at its middle, with its length.

    A crossing at a junction, or on a link tidying dropped, is not a stop point, as the junction is said there. A
    bridge, tunnel or level crossing is named by what crosses it there, from the line-crossings stage's crossings: the
    river under a bridge, the railway at a level crossing. A bus stop or station is its point of interest, where the
    pack holds it, with its name. points: the tagged points read, as (record, shape); feature_of: each identifier
    (aliases too) to the feature's final one; feature_names: each final identifier's name. Returns the network with
    its stop columns, and the counts and lists for network.json."""
    stops = settings.get("stops") or {}
    feature_of = feature_of or {}
    feature_names = feature_names or {}
    at_junction_m = float(stops.get("at_junction_m", 1))
    on_line_m = float(settings.get("tolerance_m", 2)) + at_junction_m
    named_m = float(stops.get("named_from_m", 30))
    report: dict = {"placed": {c: 0 for c in STOP_CATEGORIES}, "not_placed": defaultdict(int),
                    "named_by_a_crossing": 0, "not_placed_near": []}
    on_way, nearest = ON_A_WAY.get(network_type, ()), NEAREST.get(network_type, ())
    found = [(point_category(r), r, g) for r, g in points if g.geom_type == "Point"]
    report["for_other_networks"] = sum(1 for c, _r, _g in found if c is not None and c not in on_way + nearest)
    if not net.links:
        return net, _finish_report(report)
    mx, my = _mercator(net.shape_x, net.shape_y)
    lines_m = shapely.linestrings(np.stack([mx, my], axis=1),
                                  indices=np.repeat(np.arange(net.links, dtype=np.intp), net.shape_count))
    line_len = shapely.length(lines_m)
    length_m = net.link_length_dm.astype(np.float64) / 10
    scale = np.where(line_len > 0, length_m / np.where(line_len > 0, line_len, 1), 0.0)
    names_by_cat = {CROSSING: "pedestrian crossings", LEVEL_CROSSING: "level crossings", BUS_STOP: "bus stops",
                    STATION: "stations", BRIDGE: "bridges", TUNNEL: "tunnels", CULVERT: "culverts"}
    crossed = _Crossings(list(crossings), feature_of)

    def class_mask(key: str) -> np.ndarray:
        wanted = stops.get(key)
        if network_type != "roads" or not wanted:
            return np.ones(net.links, dtype=bool)
        return np.isin(net.link_class, [CLASSES.index(c) for c in wanted])

    def fid_of(k: int) -> str | None:
        return net.feature_ids[net.link_feature[k]] if net.link_feature[k] >= 0 else None

    rows: list[tuple] = []   # (link index, metres along, category, words, feature, metres long)

    def name_by_crossing(k: int, kind: str, x: float, y: float, lat: float, within_m: float) -> str:
        other = crossed.other(fid_of(k), kind, x, y, lat, within_m)
        words = feature_names.get(other, "") if other else ""
        if words:
            report["named_by_a_crossing"] += 1
        return words

    # The links of each way, by way number.
    wl_link = np.repeat(np.arange(net.links, dtype=np.intp), net.way_count.astype(np.intp))
    o = np.argsort(net.way_ids, kind="stable")
    wl_ids, wl_link = net.way_ids[o], wl_link[o]

    def links_of(way_id: int) -> np.ndarray:
        return wl_link[np.searchsorted(wl_ids, way_id, "left"):np.searchsorted(wl_ids, way_id, "right")]

    # Points of a way: a crossing or a level crossing.
    mine = [(c, r, g) for c, r, g in found if c in on_way]
    if mine:
        wkeys = point_key(ways.x, ways.y)
        wway = np.repeat(np.arange(len(ways.ids), dtype=np.intp), np.diff(ways.offsets))
        ko = np.argsort(wkeys, kind="stable")
        wkeys, wway = wkeys[ko], wway[ko]
        crossing_ok = class_mask("crossing_classes")
        pairs_i, pairs_k = [], []
        for i, (c, r, g) in enumerate(mine):
            key = int(point_key(np.array([round(g.x * SCALE)]), np.array([round(g.y * SCALE)]))[0])
            hit = wway[np.searchsorted(wkeys, key, "left"):np.searchsorted(wkeys, key, "right")]
            ks = np.unique(np.concatenate([links_of(int(ways.ids[w])) for w in hit])) if len(hit) else []
            ks = [int(k) for k in ks if c != CROSSING or crossing_ok[k]]
            if not ks:
                where = "road or service link" if c == CROSSING and network_type == "roads" else "link"
                report["not_placed"][f"{names_by_cat[c]} on no {where}"] += 1
            for k in ks:
                pairs_i.append(i)
                pairs_k.append(k)
        if pairs_i:
            pi, pk = np.array(pairs_i, dtype=np.intp), np.array(pairs_k, dtype=np.intp)
            gx = np.array([mine[i][2].x for i in pairs_i]) * SCALE
            gy = np.array([mine[i][2].y for i in pairs_i]) * SCALE
            pts = shapely.points(np.stack(_mercator(gx, gy), axis=1))
            dist = _metres_at(shapely.distance(lines_m[pk], pts), gy)
            along = shapely.line_locate_point(lines_m[pk], pts) * scale[pk]
            best: dict[int, tuple] = {}
            for n in np.lexsort((pk, dist, pi)).tolist():
                best.setdefault(int(pi[n]), (float(dist[n]), int(pk[n]), float(along[n]), pts[n]))
            lat_of = dict(zip(pairs_i, gy.tolist()))
            for i, (d, k, a, p) in sorted(best.items()):
                c, r, _g = mine[i]
                if d > on_line_m or a < at_junction_m or a > length_m[k] - at_junction_m:
                    report["not_placed"][f"{names_by_cat[c]} at a junction"] += 1
                    continue
                if c == CROSSING:
                    words = crossing_words(r, stops)
                else:
                    words = name_by_crossing(k, "level crossing", p.x, p.y, lat_of[i], named_m)
                rows.append((k, a, c, words, feature_of.get(r["id"]), 0.0))

    # Points beside a line: a bus stop or a station, on the nearest link within a distance.
    for c in nearest:
        near_m = float(stops.get("bus_stop_m" if c == BUS_STOP else "station_m", 25 if c == BUS_STOP else 150))
        mine = [(r, g) for cc, r, g in found if cc == c]
        mask = np.flatnonzero(class_mask("bus_stop_classes")) if c == BUS_STOP else np.arange(net.links)
        if not mine:
            continue
        gx = np.array([g.x for _r, g in mine]) * SCALE
        gy = np.array([g.y for _r, g in mine]) * SCALE
        pts = shapely.points(np.stack(_mercator(gx, gy), axis=1))
        if not len(mask):
            report["not_placed"][f"{names_by_cat[c]} with no link within {near_m:g} metres"] += len(mine)
            continue
        tree = shapely.STRtree(lines_m[mask])
        widest = near_m / float(np.cos(np.radians(np.abs(gy).max() / SCALE)))
        (pi, ti), dist = tree.query_nearest(pts, max_distance=widest, return_distance=True, all_matches=True)
        best = {}
        for n in np.lexsort((mask[ti], dist, pi)).tolist():
            if float(_metres_at(dist[n], gy[pi[n]])) <= near_m:
                best.setdefault(int(pi[n]), int(mask[ti[n]]))
        for i, (r, g) in enumerate(mine):
            fid = feature_of.get(r["id"])
            words = (feature_names.get(fid) if fid else "") or name_of(r)
            if i not in best:
                report["not_placed"][f"{names_by_cat[c]} with no link within {near_m:g} metres"] += 1
                report["not_placed_near"].append({"at": [round(g.x, 7), round(g.y, 7)],
                                                  "category": STOP_CATEGORIES[c], "name": words})
                continue
            k = best[i]
            a = float(shapely.line_locate_point(lines_m[k], pts[i])) * float(scale[k])
            rows.append((k, a, c, words, fid, 0.0))

    # Bridges and tunnels: the stretches of each link whose ways are marked, as the ways' ends put onto the link.
    spans: dict[tuple[int, int], list[list[float]]] = defaultdict(list)
    for wi, tags in enumerate(ways.tags):
        c = section_category(tags, stops)
        if c is None:
            continue
        ks = links_of(int(ways.ids[wi]))
        if not len(ks):
            report["not_placed"][f"{names_by_cat[c]} on a link tidying dropped"] += 1
            continue
        s, e = int(ways.offsets[wi]), int(ways.offsets[wi + 1]) - 1
        ends = shapely.points(np.stack(_mercator(ways.x[[s, e]], ways.y[[s, e]]), axis=1))
        for k in ks.tolist():
            a, b = sorted(shapely.line_locate_point(lines_m[k], ends).tolist())
            if b > a:
                spans[(k, c)].append([a, b])
    for (k, c), got in sorted(spans.items()):
        got.sort()
        merged = [got[0]]
        for a, b in got[1:]:
            if a <= merged[-1][1] + at_junction_m:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for a, b in merged:
            mid = shapely.line_interpolate_point(lines_m[k], (a + b) / 2)
            long_m = (b - a) * float(scale[k])
            lat = math.degrees(2 * math.atan(math.exp(math.radians(mid.y / METRES_PER_DEGREE))) - math.pi / 2) * SCALE
            words = name_by_crossing(k, STOP_CATEGORIES[c], mid.x, mid.y, lat, named_m + long_m / 2)
            rows.append((k, (a + b) / 2 * float(scale[k]), c, words, None, long_m))

    # Bridges over a waterway: each crossing where its feature goes under a bridge, on the nearest link of that
    # feature within named_from_m, named by what goes over (P5-T1f, design 5.4). Its length is not known, so is 0.
    if network_type == "waterways" and crossed.under:
        by_feature: dict[str, list[int]] = defaultdict(list)
        for k in np.flatnonzero(net.link_feature >= 0).tolist():
            by_feature[net.feature_ids[net.link_feature[k]]].append(k)
        for fid in sorted(crossed.under):
            ks = np.array(by_feature.get(fid, ()), dtype=np.intp)
            for cx, cy, other in crossed.under[fid]:
                lat = math.degrees(2 * math.atan(math.exp(math.radians(cy / METRES_PER_DEGREE))) - math.pi / 2) * SCALE
                pt = shapely.Point(cx, cy)
                dist = _metres_at(shapely.distance(lines_m[ks], pt), lat) if len(ks) else np.zeros(0)
                if not len(ks) or float(dist.min()) > named_m:
                    report["not_placed"][f"bridges over a waterway with no link of it within {named_m:g} metres"] += 1
                    continue
                k = int(ks[int(np.argmin(dist))])
                words = feature_names.get(other, "")
                if words:
                    report["named_by_a_crossing"] += 1
                rows.append((k, float(shapely.line_locate_point(lines_m[k], pt)) * float(scale[k]), BRIDGE, words,
                             None, 0.0))

    # The columns, in order of link, distance along and category, words and features in the network's lists.
    names = {n: i for i, n in enumerate(net.names)}
    used = {f: i for i, f in enumerate(net.feature_ids)}
    rows = [(k, round(min(max(a, 0.0), float(length_m[k])) * 10), c, w or "", f or "", round(ln * 10))
            for k, a, c, w, f, ln in rows]
    rows.sort()
    for _k, _a, c, _w, _f, _ln in rows:
        report["placed"][STOP_CATEGORIES[c]] += 1
    out = replace(
        net,
        stop_link=np.array([k + 1 for k, *_ in rows], dtype=np.int32),
        stop_along_dm=np.array([a for _k, a, *_ in rows], dtype=np.uint32),
        stop_category=np.array([c for _k, _a, c, *_ in rows], dtype=np.uint8),
        stop_words=np.array([names.setdefault(w, len(names)) if w else -1 for *_x, w, _f, _ln in rows],
                            dtype=np.int32),
        stop_feature=np.array([used.setdefault(f, len(used)) if f else -1 for *_x, f, _ln in rows], dtype=np.int32),
        stop_length_dm=np.array([ln for *_x, ln in rows], dtype=np.uint32))
    out.names, out.feature_ids = list(names), list(used)
    return out, _finish_report(report)


# Confluences and mouths (P5-T1f) --------------------------------------------------------------------------------

def rivers_meet(net: Network, rules: dict, seas: list = (), lakes: list = ()) -> tuple[Network, dict]:
    """The waterways' confluences and mouths (design 5.5), from the links that flow:

    * A junction where two or more links flow in and one flows out is a confluence, and records its main river: the
      incoming link with the outgoing link's name; failing that, the larger kind (rules' size); failing that, the
      longer. The others join it.
    * A downstream end, a dead end where a link flows in, within mouth_m of the water of seas is a mouth, and records
      the most detailed of them (the highest layer rank, then the smallest); failing that, within lake_m of a lake, it
      records the smallest. seas: (record, shape in degrees, layer rank); lakes: (record, shape in degrees).

    Returns the network with its junction kinds, junction_main and junction_water, and the lists for network.json: the
    mouths, the downstream ends of the kinds of listed_ends that are not mouths, and the points where two flowing
    links are drawn against each other (both flow in, or both out), as a river drawn upstream shows there."""
    report: dict = {"confluences": 0, "main_river_by": {"name": 0, "size": 0, "length": 0}, "mouths": [],
                    "ends_not_mouths": 0, "ends_not_mouths_listed": [], "drawn_against_each_other": []}
    if not net.junctions:
        return net, report
    size = rules.get("size") or {}
    mouth_m = float(rules.get("mouth_m", 100))
    lake_m = float(rules.get("lake_m", 10))
    listed = set(rules.get("listed_ends") or ())
    look = _looker(net)
    flows = (net.link_flags & FLOWS).astype(bool)
    kind = net.junction_kind.copy()
    main = np.zeros(net.junctions, dtype=np.int32)
    water = np.full(net.junctions, -1, dtype=np.int32)
    used = {f: i for i, f in enumerate(net.feature_ids)}

    def ranking(k: int, out_name: int) -> tuple:
        return (bool(out_name >= 0 and net.link_name[k - 1] == out_name),
                size.get(net.kinds[net.link_kind[k - 1]], 0), int(net.link_length_dm[k - 1]), -k)

    ends: list[tuple[int, int]] = []   # (junction, the link flowing into it)
    for j in range(1, net.junctions + 1):
        at = look(j)
        ins = [-s for s in at if s < 0 and flows[-s - 1]]
        outs = [s for s in at if s > 0 and flows[s - 1]]
        if kind[j - 1] == JUNCTION and len(ins) >= 2 and len(outs) == 1:
            out_name = int(net.link_name[outs[0] - 1])
            ranked = sorted(ins, key=lambda k: ranking(k, out_name), reverse=True)
            a, b = ranking(ranked[0], out_name), ranking(ranked[1], out_name)
            report["main_river_by"]["name" if a[0] != b[0] else "size" if a[1] != b[1] else "length"] += 1
            kind[j - 1] = CONFLUENCE
            main[j - 1] = ranked[0]
            report["confluences"] += 1
        elif kind[j - 1] == DEAD_END and ins:
            ends.append((j, ins[0]))
        elif kind[j - 1] == NAME_CHANGE and (len(ins) == 2 or len(outs) == 2):
            report["drawn_against_each_other"].append({
                "at": _at(net, j), "waterways": sorted(_link_words(net, abs(s)) for s in at),
                "both": "flow in" if len(ins) == 2 else "flow out"})

    seas, lakes = list(seas), list(lakes)
    sea_tree = shapely.STRtree(np.array([w[1] for w in seas], dtype=object)) if seas else None
    lake_tree = shapely.STRtree(np.array([w[1] for w in lakes], dtype=object)) if lakes else None

    def nearest(found: list, tree, x: float, y: float, within_m: float, key) -> tuple | None:
        if tree is None:
            return None
        pt = shapely.Point(x, y)
        reach = within_m / METRES_PER_DEGREE / max(math.cos(math.radians(y)), 0.01)
        near = [i for i in tree.query(pt, predicate="dwithin", distance=reach).tolist()
                if _metres_between(pt, found[i][1]) <= within_m]
        return min((found[i] for i in near), key=key) if near else None

    for j, k in ends:
        x, y = int(net.junction_x[j - 1]) / SCALE, int(net.junction_y[j - 1]) / SCALE
        got = nearest(seas, sea_tree, x, y, mouth_m, lambda w: (-w[2], float(shapely.area(w[1])), w[0]["id"]))
        if got is None:
            got = nearest(lakes, lake_tree, x, y, lake_m, lambda w: (float(shapely.area(w[1])), w[0]["id"]))
        if got is None:
            report["ends_not_mouths"] += 1
            if net.kinds[net.link_kind[k - 1]] in listed:
                report["ends_not_mouths_listed"].append({"at": [x, y], "waterway": _link_words(net, k)})
            continue
        r = got[0]
        kind[j - 1] = MOUTH
        water[j - 1] = used.setdefault(r["id"], len(used))
        report["mouths"].append({"at": [x, y], "waterway": _link_words(net, k), "water": r.get("name") or "",
                                 "water_id": r["id"], "layer": r.get("layer") or ""})
    out = replace(net, junction_kind=kind.astype(np.uint8), junction_main=main, junction_water=water)
    out.feature_ids = list(used)
    return out, report


# The coastline (P5-T1g) -----------------------------------------------------------------------------------------

def coast_areas(lands: list[tuple[dict, object]], land_layers: list[str]) -> list[int]:
    """The land areas whose coast makes the coastline, as indexes into lands (record, shape): every area of the most
    detailed of land_layers (listed most detailed first, as counties, regions, countries), and an area of a less
    detailed layer only where no area already chosen lies inside it, as a country with no counties in the pack
    (design 5.5). So the coastline stops at every border of the most detailed areas, which are every region's and
    country's borders too."""
    chosen: list[int] = []
    inside: list = []
    for layer in land_layers:
        mine = [i for i, (r, g) in enumerate(lands) if r.get("layer") == layer and g is not None and not g.is_empty]
        if inside:
            tree = shapely.STRtree(np.array(inside, dtype=object))
            mine = [i for i in mine if not len(tree.query(lands[i][1], predicate="contains"))]
        chosen += mine
        inside += [shapely.point_on_surface(lands[i][1]) for i in mine]
    return sorted(chosen)


def find_coast(lands: list[tuple[dict, object]], chosen: list[int], sea_outline: list, rules: dict,
               executor=None) -> list[tuple[np.ndarray, bool, int]]:
    """Each chosen area's coast, found as the coast-stretches stage finds it, with its own functions: where the area's
    outline lies on the outline of the sea (the oceans layer, which holds all the water), or on a sliver of a
    neighbour of the same layer counted as sea (under sliver_km2, touching the sea), joined into lines over breaks
    under gap_m. A sliver counted as sea for a neighbour is not coast of its own area, so the shore there is one
    area's, not two side by side. Returns each line as (points in degrees, closed, the area's index in lands)."""
    from mapdata.stages import coast_stretches as cs

    if not chosen or not sea_outline:
        return []
    sea_edges, _owner = cs.edge_lines(list(sea_outline))
    sea_tree = shapely.STRtree(sea_edges)
    km2 = float(rules.get("sliver_km2", 0.05))
    gap_m = float(rules.get("gap_m", 100))
    slivers: dict[str, tuple] = {}
    for layer in sorted({lands[i][0]["layer"] for i in chosen}):
        own = {i: g for i, (r, g) in enumerate(lands) if r.get("layer") == layer and g is not None}
        found = cs.find_slivers(own, sea_tree, km2)
        tree = shapely.STRtree(np.array([shapely.boundary(p) for _o, p in found], dtype=object)) if found else None
        slivers[layer] = (found, tree)
    # The slivers each chosen area counts as sea, and so those to take from their own areas.
    near_slivers: dict[int, list[int]] = {}
    given: dict[int, list] = defaultdict(list)
    for i in chosen:
        found, tree = slivers[lands[i][0]["layer"]]
        if tree is None:
            continue
        mine = [k for k in tree.query(shapely.boundary(lands[i][1]), predicate="intersects").tolist()
                if found[k][0] != i]
        near_slivers[i] = mine
        for k in mine:
            given[found[k][0]].append(found[k][1])
    jobs, out = [], []
    batch, points = [], 0
    for i in chosen:
        shape_ = lands[i][1]
        if given.get(i):
            shape_ = shapely.difference(shape_, shapely.union_all(np.array(given[i], dtype=object)))
            if shape_.is_empty:
                continue
        outline = shapely.boundary(shape_)
        hits = sea_tree.query(outline, predicate="intersects")
        if not len(hits):
            continue
        found, _tree = slivers[lands[i][0]["layer"]]
        sl = [shapely.boundary(found[k][1]) for k in near_slivers.get(i, ())]
        batch.append((i, shapely.to_wkb(outline), shapely.to_wkb(sea_edges[np.sort(hits)]),
                      shapely.to_wkb(np.array(sl, dtype=object)) if sl else None))
        points += int(shapely.get_num_coordinates(outline)) + len(hits) * cs.CHUNK
        if points >= cs.BATCH_POINTS:
            jobs.append((batch, gap_m))
            batch, points = [], 0
    if batch:
        jobs.append((batch, gap_m))
    results = [executor.submit(cs.area_job, j) for j in jobs] if executor is not None else jobs
    for got in results:
        for i, lines, _sea_km, _sliver_km in (got.result() if executor is not None else cs.area_job(got)):
            out += [(np.asarray(c, dtype=np.float64), bool(closed), i) for c, closed, _km in lines]
    return out


def _land_on_left(c: np.ndarray, area) -> bool:
    """Whether the land of area lies on the left of the line c (degrees), tested a metre either side of its longest
    steps; True where no step tells."""
    d = np.diff(c, axis=0)
    lat = np.radians((c[1:, 1] + c[:-1, 1]) / 2)
    ex, ny = d[:, 0] * np.cos(lat) * METRES_PER_DEGREE, d[:, 1] * METRES_PER_DEGREE
    seg = np.hypot(ex, ny)
    for k in np.argsort(-seg, kind="stable")[:8].tolist():
        if seg[k] <= 0:
            break
        off = min(1.0, seg[k] / 4)
        mx, my = (c[k] + c[k + 1]) / 2
        dlon = -ny[k] / seg[k] * off / (METRES_PER_DEGREE * max(math.cos(lat[k]), 0.01))
        dlat = ex[k] / seg[k] * off / METRES_PER_DEGREE
        left = bool(shapely.contains_xy(area, mx + dlon, my + dlat))
        right = bool(shapely.contains_xy(area, mx - dlon, my - dlat))
        if left != right:
            return left
    return True


def _snap_ends(lines: list[list], end_m: float) -> list[dict]:
    """The ends of open lines of two different areas within end_m of each other joined, nearest first, each end once,
    at the middle of the two: where a border reaches the coast, the two areas' coasts meet there, though their
    outlines may not quite agree. Each line is [points, closed, area]; changed in place. Returns the joins made."""
    from mapdata.stages import coast_stretches as cs

    ends = [(n, side) for n, (c, closed, _i) in enumerate(lines) if not closed for side in (0, -1)]
    if len(ends) < 2:
        return []
    pts = np.array([lines[n][0][side] for n, side in ends])
    tree = shapely.STRtree(shapely.points(pts))
    reach = end_m / METRES_PER_DEGREE / max(0.01, math.cos(math.radians(min(85.0, float(np.abs(pts[:, 1]).max())))))
    a, b = tree.query(shapely.points(pts), predicate="dwithin", distance=reach)
    keep = a < b
    a, b = a[keep], b[keep]
    d = cs._metres(pts[a], pts[b])
    pairs = sorted((float(m), int(p), int(q)) for m, p, q in zip(d, a, b)
                   if m <= end_m and lines[ends[p][0]][2] != lines[ends[q][0]][2])
    used: set[int] = set()
    joins = []
    for m, p, q in pairs:
        if p in used or q in used:
            continue
        used.update((p, q))
        mid = (pts[p] + pts[q]) / 2
        for e in (p, q):
            n, side = ends[e]
            lines[n][0][side] = mid
        joins.append({"at": [round(float(mid[0]), 7), round(float(mid[1]), 7)], "metres": round(m, 1),
                      "areas": sorted((lines[ends[p][0]][2], lines[ends[q][0]][2]))})
    return joins


def coastline(lands: list[tuple[dict, object]], sea_outline: list, seas: list, cfg: dict,
              waterways: Network | None = None, near=None, executor=None) -> tuple[Network, dict]:
    """The coastline as a network (P5-T1g, design 5.5), from the land areas' outlines where they meet the sea:

    * lands: the land layers' areas, (record, shape in degrees); the coast is that of the most detailed (coast_areas).
    * sea_outline: the shapes of the sea layer that holds all the water, the oceans, on whose outline the coast lies.
    * seas: (record, shape, layer rank) of the sea layers, for the sea each link lies on: the most detailed water
      touching it, as the coast-stretches stage chooses it, a run under sea_km going to the longer run beside it.
    * waterways: the waterways network, whose mouths on the sea make junctions of the coast, each where its river
      first reaches the sea (_mouths_on_the_sea).
    * near: the coverage widened as every reading box is, or None for the whole coast.

    Each link is drawn with its land on its left and records its land (link_left, and its feature) and sea
    (link_right). Its junctions are where a border reaches the coast, of kind tripoint, as the land, its neighbour and
    the sea meet there (two areas' coasts whose ends are within end_m are joined at the middle of the two); and where a
    river or canal (mouth_kinds) reaches the sea within mouth_m of the coast, of kind mouth, recording the river (its
    feature, in junction_water); a mouth within mouth_m of a tripoint is that tripoint. Where only the sea changes is
    a name change point. An island with none of these is a loop with one name change point, at its most northerly
    point. The coast is simplified to the coast's tolerance_m, and ends where near cuts it, a dead end."""
    from mapdata.stages import coast_stretches as cs

    rules = cfg["coast"]
    report: dict = {"tripoints": [], "mouths": [], "mouths_not_on_the_coast": [], "dead_ends": [],
                    "ends_joined": 0, "ends_joined_most_metres": 0.0, "sea_changes": 0}
    end_m = float(rules.get("end_m", 100))
    mouth_m = float(rules.get("mouth_m", 100))
    sea_km = float(rules.get("sea_km", 20))
    chosen = coast_areas(lands, list(rules.get("land_layers") or ()))
    found = find_coast(lands, chosen, sea_outline, rules, executor)

    # Cut to near; each line then drawn with its land on its left.
    lines: list[list] = []
    if near is not None:
        shapely.prepare(near)
    for c, closed, i in found:
        if near is not None:
            g = shapely.LineString(c)
            if not shapely.contains(near, g):
                parts = cs._lines(shapely.line_merge(shapely.intersection(g, near)))
                for p in parts:
                    pc = shapely.get_coordinates(p)
                    if len(pc) >= 2:
                        lines.append([pc, len(pc) > 3 and bool(np.all(pc[0] == pc[-1])), i])
                continue
        lines.append([c, closed, i])
    for line in lines:
        area = lands[line[2]][1]
        shapely.prepare(area)
        if not _land_on_left(line[0], area):
            line[0] = line[0][::-1].copy()
    joins = _snap_ends(lines, end_m)
    report["ends_joined"] = len(joins)
    report["ends_joined_most_metres"] = max((j["metres"] for j in joins), default=0.0)

    # Each line cut where its sea changes, into ways of one land and one sea.
    seas = list(seas)
    if seas:
        water_edges, water_owner = cs.edge_lines([g for _r, g, _rank in seas])
        water_tree = shapely.STRtree(water_edges)
        water_ids = np.arange(len(seas), dtype=np.intp)
        detail = {w: (seas[w][2], float(shapely.area(seas[w][1]))) for w in range(len(seas))}
        allowed = {w: 1.0 for w in range(len(seas))}
    ways_c: list[np.ndarray] = []
    ways_side: list[tuple[str, str]] = []
    ends: list[np.ndarray] = []          # the points where a junction may be: open lines' ends, and sea changes
    for c, closed, i in lines:
        land = lands[i][0]["id"]
        runs = [(0, len(c) - 1, -1)]
        if seas and len(c) >= 2:
            labels = cs.step_waters(c, allowed, water_tree, water_owner, water_ids, detail)
            runs = cs.sea_runs(labels, np.diff(cs._along(c)), sea_km)
        if not closed:
            ends += [c[0], c[-1]]
        elif len(runs) > 1 and runs[0][2] != runs[-1][2]:
            ends.append(c[0])   # a ring's start, where its last sea meets its first
            report["sea_changes"] += 1
        for n, (a, b, w) in enumerate(runs):
            ways_c.append(c[a:b + 1])
            ways_side.append((land, seas[w][0]["id"] if w >= 0 else ""))
            if n:
                ends.append(c[a])
                report["sea_changes"] += 1

    # The mouths of rivers and canals on the sea, put on the coast.
    cut_points: dict[tuple[int, int], tuple[str, str]] = {}   # (x, y) in ten-millionths: (river feature, words)
    mouths = _mouths_on_the_sea(waterways, rules, (cfg.get("waterways") or {}).get("size") or {},
                                {r["id"] for r, _g, _rank in seas}, list(sea_outline))         if waterways is not None else []
    if mouths and ways_c:
        tree = shapely.STRtree(np.array([shapely.LineString(c) for c in ways_c], dtype=object))
        placed = [np.asarray(e, dtype=np.float64) for e in ends]
        for mx, my, fid, words in mouths:
            pt = shapely.Point(mx, my)
            reach = mouth_m / METRES_PER_DEGREE / max(math.cos(math.radians(my)), 0.01)
            near_w = [(round(_metres_between(pt, tree.geometries[w]), 3), w)
                      for w in tree.query(pt, predicate="dwithin", distance=reach).tolist()]
            near_w = [(d, w) for d, w in near_w if d <= mouth_m]
            if not near_w:
                report["mouths_not_on_the_coast"].append({"at": [mx, my], "waterway": words})
                continue
            _d, w = min(near_w)
            line = tree.geometries[w]
            on = shapely.line_interpolate_point(line, shapely.line_locate_point(line, pt))
            p = np.array([on.x, on.y])
            if placed:
                dist = cs._metres(np.array(placed), p)
                k = int(np.argmin(dist))
                if float(dist[k]) <= mouth_m:
                    p = placed[k]
                    key = (int(round(p[0] * SCALE)), int(round(p[1] * SCALE)))
                    cut_points.setdefault(key, (fid, words))
                    continue
            key = (int(round(p[0] * SCALE)), int(round(p[1] * SCALE)))
            c = ways_c[w]
            along = shapely.line_locate_point(line, on)
            steps = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(c, axis=0).T))])
            at = int(np.clip(np.searchsorted(steps, along, side="right"), 1, len(c) - 1))
            ways_c[w] = np.insert(c, at, np.array(key, dtype=np.float64) / SCALE, axis=0)
            # The tree is not made again: the point put in lies on the line, so the line it holds is where it was,
            # and the distances along it the same. Made again for each mouth, it took the world's 1,815 mouths
            # over 3 hours (P5-T1m).
            placed.append(np.array(key, dtype=np.float64) / SCALE)
            cut_points[key] = (fid, words)

    # The network, built as the others are, its ways cut at each mouth.
    n = len(ways_c)
    counts_ = np.array([len(c) for c in ways_c], dtype=np.intp)
    offsets = _offsets(counts_)
    xy = np.concatenate(ways_c) if n else np.zeros((0, 2))
    ways = Ways(np.arange(1, n + 1, dtype=np.int64),
                [{"kind": "coastline", "class": "coast", "sides": s} for s in ways_side], offsets,
                np.rint(xy[:, 0] * SCALE).astype(np.int64), np.rint(xy[:, 1] * SCALE).astype(np.int64))
    cut_keys = point_key(np.array([k[0] for k in cut_points], dtype=np.int64),
                         np.array([k[1] for k in cut_points], dtype=np.int64))
    settings = {**cfg, "tolerance_m": float(rules.get("tolerance_m", 10))}
    net = build_network(ways, rules, settings, network_type="coast", cut_at=cut_keys)
    net.link_feature = net.link_left.copy()
    net.way_count = np.zeros(net.links, dtype=np.int32)
    net.way_ids = np.zeros(0, dtype=np.int64)

    # Each junction made what it is: a tripoint where the land changes, a mouth where a river reaches the sea.
    name_of_fid = {r["id"]: r.get("name") or "" for r, _g in lands}
    name_of_fid.update({r["id"]: r.get("name") or "" for r, _g, _rank in seas})
    used = {f: i for i, f in enumerate(net.feature_ids)}
    look = _looker(net)
    kind = net.junction_kind.copy()
    water = np.full(net.junctions, -1, dtype=np.int32)
    for j in range(1, net.junctions + 1):
        at = look(j)
        lands_here = sorted({net.feature_ids[net.link_left[abs(s) - 1]] for s in at if net.link_left[abs(s) - 1] >= 0})
        x, y = int(net.junction_x[j - 1]), int(net.junction_y[j - 1])
        mouth = cut_points.get((x, y))
        if len(lands_here) > 1:
            kind[j - 1] = TRIPOINT
            report["tripoints"].append({"at": [x / SCALE, y / SCALE], "areas": [name_of_fid[f] for f in lands_here]})
        elif mouth is not None:
            kind[j - 1] = MOUTH
        elif kind[j - 1] == DEAD_END:
            report["dead_ends"].append({"at": [x / SCALE, y / SCALE], "area": ", ".join(name_of_fid[f]
                                                                                         for f in lands_here)})
        if mouth is not None:
            fid, words = mouth
            if fid:
                water[j - 1] = used.setdefault(fid, len(used))
            report["mouths"].append({"at": [x / SCALE, y / SCALE], "waterway": words,
                                     "at_a_tripoint": bool(kind[j - 1] == TRIPOINT)})
    net = replace(net, junction_kind=kind.astype(np.uint8), junction_water=water)
    net.feature_ids = list(used)
    report["areas"] = len(chosen)
    report["ends_joined_listed"] = [{**j, "areas": [name_of_fid[lands[i][0]["id"]] for i in j["areas"]]}
                                    for j in joins if j["metres"] > 0]
    return net, report


def _mouths_on_the_sea(waterways: Network, rules: dict, size: dict, sea_ids: set[str],
                       sea_outline: list) -> list[tuple[float, float, str, str]]:
    """The waterways' mouths on the sea of the kinds of mouth_kinds (rivers and canals, not streams), each where its
    river first reaches the sea going downstream, as a river drawn on down its estuary ends far out in the water:
    (lon, lat, the waterway's feature or "", its words), the larger first, then by name and place."""
    kinds = set(rules.get("mouth_kinds") or ())
    look = _looker(waterways)
    flows = (waterways.link_flags & FLOWS).astype(bool)
    tree = shapely.STRtree(np.array(sea_outline, dtype=object)) if len(sea_outline) else None
    for g in sea_outline:
        shapely.prepare(g)   # an ocean has a great many points; prepared, each test is quick

    def wet(c: np.ndarray) -> np.ndarray:
        out = np.zeros(len(c), dtype=bool)
        if tree is not None:
            for g in tree.query(shapely.multipoints(c)).tolist():
                out |= shapely.contains_xy(sea_outline[g], c[:, 0], c[:, 1])
        return out

    def upstream(k: int) -> int:
        """The link flowing into the start of link k: a confluence's main river, else the only one, else 0."""
        j = int(waterways.link_start[k - 1])
        if waterways.junction_kind[j - 1] == CONFLUENCE:
            return int(waterways.junction_main[j - 1])
        ins = [-s for s in look(j) if s < 0 and flows[-s - 1] and -s != k]
        return ins[0] if len(ins) == 1 else 0

    def reaches(k: int) -> tuple[float, float]:
        """Where the water flowing down link k first reaches the sea."""
        c = waterways.shape(k)
        seen = {k}
        while True:
            w = wet(c)
            f = int(np.argmax(w)) if w.any() else len(c) - 1
            if f > 0 or not w.any():
                break
            up = upstream(k)
            if not up or up in seen:
                break
            seen.add(up)
            k, c = up, waterways.shape(up)
        if not w.any():
            return float(c[-1][0]), float(c[-1][1])
        if f == 0:
            return float(c[0][0]), float(c[0][1])
        seg = shapely.LineString(c[f - 1:f + 1])
        hits = [shapely.get_coordinates(shapely.intersection(seg, shapely.boundary(sea_outline[g])))
                for g in tree.query(seg).tolist()]
        hits = [h for h in hits if len(h)]
        if not hits:
            return float(c[f][0]), float(c[f][1])
        pts = np.concatenate(hits)
        near = pts[int(np.argmin(np.hypot(*(pts - c[f - 1]).T)))]
        return float(near[0]), float(near[1])

    out = []
    for j in np.flatnonzero(waterways.junction_kind == MOUTH).tolist():
        w = int(waterways.junction_water[j])
        if w < 0 or waterways.feature_ids[w] not in sea_ids:
            continue
        ins = [-s for s in look(j + 1) if s < 0] or [abs(s) for s in look(j + 1)]
        k = ins[0]
        kind = waterways.kinds[waterways.link_kind[k - 1]]
        if kind not in kinds:
            continue
        f = int(waterways.link_feature[k - 1])
        x, y = reaches(k)
        out.append((-size.get(kind, 0), _link_words(waterways, k), round(x, 7), round(y, 7),
                    waterways.feature_ids[f] if f >= 0 else ""))
    out.sort()
    return [(x, y, fid, words) for _s, words, x, y, fid in out]


# The borders (P5-T1h) -------------------------------------------------------------------------------------------

def _rings(areas: list[tuple[dict, object]]) -> list[tuple[int, np.ndarray]]:
    """Every ring of every area's outline, drawn with its area on its left (outer rings anticlockwise, holes
    clockwise), as (its area, an index into areas; its points in whole ten-millionths of a degree, the first again at
    the end). Repeated points are left out."""
    out = []
    for i, (_r, g) in enumerate(areas):
        if g is None or g.is_empty:
            continue
        for rg in shapely.get_rings(shapely.get_parts(shapely.orient_polygons(g))):
            c = np.rint(shapely.get_coordinates(rg) * SCALE).astype(np.int64)
            if len(c) > 1:
                c = c[np.concatenate([[True], np.any(c[1:] != c[:-1], axis=1)])]
            if len(c) >= 4:
                out.append((i, c))
    return out


def _edges(rings: list[tuple[int, np.ndarray]]) -> dict[str, np.ndarray]:
    """Every edge of the rings: its start and end, its area and its ring (the edges of one ring are together and in
    order)."""
    cols: dict[str, list] = {k: [] for k in ("sx", "sy", "ex", "ey", "area", "ring")}
    for n, (i, c) in enumerate(rings):
        cols["sx"].append(c[:-1, 0])
        cols["sy"].append(c[:-1, 1])
        cols["ex"].append(c[1:, 0])
        cols["ey"].append(c[1:, 1])
        cols["area"].append(np.full(len(c) - 1, i, dtype=np.intp))
        cols["ring"].append(np.full(len(c) - 1, n, dtype=np.intp))
    out = {}
    for k, v in cols.items():
        dtype = np.intp if k in ("area", "ring") else np.int64
        out[k] = np.concatenate(v).astype(dtype) if v else np.zeros(0, dtype=dtype)
    return out


def _with_touching_points(rings: list[tuple[int, np.ndarray]], e: dict[str, np.ndarray],
                          right: np.ndarray) -> tuple[list[tuple[int, np.ndarray]], int]:
    """The rings with each point of another ring that lies on one of their edges with no neighbour (within half a
    ten-millionth of a degree, about a centimetre) put into that edge, as where one area's outline runs straight past
    the point where two of its neighbours meet. Also how many points were put in. A layer cleaned as one coverage
    (AD-16) has none."""
    lonely = np.flatnonzero(right < 0)
    if not len(lonely):
        return rings, 0
    pts = np.unique(np.concatenate([c[:-1] for _i, c in rings]), axis=0)
    tree = shapely.STRtree(shapely.points(pts.astype(np.float64)))
    segs = shapely.linestrings(np.stack([np.stack([e["sx"][lonely], e["sy"][lonely]], axis=1),
                                         np.stack([e["ex"][lonely], e["ey"][lonely]], axis=1)], axis=1)
                               .astype(np.float64))
    which, hit = tree.query(segs, predicate="dwithin", distance=0.5)
    found: dict[int, list] = defaultdict(list)
    for w, h in zip(which.tolist(), hit.tolist()):
        k = int(lonely[w])
        px, py = int(pts[h][0]), int(pts[h][1])
        if (px, py) in ((int(e["sx"][k]), int(e["sy"][k])), (int(e["ex"][k]), int(e["ey"][k]))):
            continue
        found[k].append((px, py))
    if not found:
        return rings, 0
    ring_at = _offsets(np.array([len(c) - 1 for _i, c in rings], dtype=np.intp))
    touched = {int(e["ring"][k]) for k in found}
    out, added = [], 0
    for n, (i, c) in enumerate(rings):
        lo, hi = int(ring_at[n]), int(ring_at[n + 1])
        if n not in touched:
            out.append((i, c))
            continue
        parts = []
        for k in range(lo, hi):
            parts.append(c[k - lo:k - lo + 1])
            if k in found:
                sx, sy = c[k - lo]
                extra = sorted(set(found[k]), key=lambda p: (p[0] - sx) ** 2 + (p[1] - sy) ** 2)
                parts.append(np.array(extra, dtype=np.int64))
                added += len(extra)
        parts.append(c[-1:])
        out.append((i, np.concatenate(parts)))
    return out, added


def _neighbours(e: dict[str, np.ndarray]) -> tuple[np.ndarray, int]:
    """Each edge's neighbour: the area whose outline has the same edge drawn the other way, as neighbouring areas of
    one layer share their points exactly (AD-16), or -1 for none. Also how many edges are drawn twice the same way,
    where two areas overlap."""
    n = len(e["sx"])
    if not n:
        return np.zeros(0, dtype=np.intp), 0
    a = point_key(e["sx"], e["sy"])
    b = point_key(e["ex"], e["ey"])
    uniq, inv = np.unique(np.concatenate([a, b]), return_inverse=True)
    inv = inv.reshape(-1).astype(np.int64)
    ia, ib = inv[:n], inv[n:]
    code, rev = ia * len(uniq) + ib, ib * len(uniq) + ia
    order = np.argsort(code, kind="stable")
    ordered = code[order]
    twice = int(n - len(np.unique(ordered)))
    pos = np.minimum(np.searchsorted(ordered, rev), n - 1)
    found = ordered[pos] == rev
    return np.where(found, e["area"][order[pos]], -1).astype(np.intp), twice


def _runs(labels: np.ndarray, keep: np.ndarray) -> list[tuple[int, int]]:
    """One ring's edges, kept or not, cut into runs of kept edges of one label, each as (first edge, edge after the
    last). A run may wrap round the ring's start, its end then over the ring's length; a ring whose edges are all kept
    with one label is one run, all the way round."""
    n = len(labels)
    brk = ~keep | np.r_[labels[:1] != labels[-1:], labels[1:] != labels[:-1]] | np.r_[~keep[-1:], ~keep[:-1]]
    if not brk.any():
        return [(0, n)]
    out = []
    for s in np.flatnonzero(brk & keep).tolist():
        t = s + 1
        while not brk[t % n]:
            t += 1
        out.append((s, t))
    return out


def _outside_parts(c: np.ndarray, labels: np.ndarray, gap_m: float, sea_km: float) -> list[tuple[int, int, int]]:
    """A line of an area's outline with no neighbour of its layer, cut into parts on the sea and parts on nothing, a
    part of either under gap_m going to the longer part beside it; each part on the sea cut where its sea changes, as
    the coast is (sea_runs). Each part as (first step, step after the last, sea or -1)."""
    from mapdata.stages import coast_stretches as cs

    step_km = np.diff(cs._along(c))
    out = []
    for a, b, w in cs.sea_runs(np.where(labels >= 0, 0, 1), step_km, gap_m / 1000):
        if w == 1:
            out.append((a, b, -1))
        else:
            out += [(a + p, a + q, s) for p, q, s in cs.sea_runs(labels[a:b], step_km[a:b], sea_km)]
    return out


def borders(areas: list[tuple[dict, object]], seas: list, cfg: dict, near=None) -> tuple[Network, dict]:
    """The borders of one administrative layer as a network (P5-T1h, design 5.6), from its areas' outlines (record,
    shape in degrees), which meet exactly at the points they share (AD-16):

    * Each edge of an area's outline, drawn with the area on its left, is matched with its neighbour's same edge drawn
      the other way, so each border is found once, with its two areas: the shared edges the build already makes.
    * An edge with no neighbour is on the sea where it lies on the outline of a water of seas (record, shape, layer
      rank), the most detailed there, as the coast is found; else on nothing, as at the edge of a regional pack's
      areas, and listed. A part of either under gap_m goes to the longer part beside it, and the sea changes as the
      coast's does, a run under sea_km going to the longer run beside it. An edge along the 180 degree line or round
      the South Pole is artificial (AD-17), and left out.
    * The lines of one pair of areas are links, cut where near ends (dead ends) and simplified to tolerance_m. Each
      records its left and right area (link_left, link_right: the area and its neighbour or sea, -1 for nothing) in
      its own direction; its feature is its left area.
    * A junction where three or more links meet is a tripoint: where three or more areas meet, counting the sea as
      one, so also where a border reaches the coast. Where only the sea changes is a name change point, and an island
      or an enclave is a loop with one name change point at its most northerly point.

    Returns the network and its part of network.json."""
    from mapdata.stages import coast_stretches as cs

    rules = cfg["borders"]
    gap_m = float(rules.get("gap_m", 100))
    sea_km = float(rules.get("sea_km", 20))
    report: dict = {"areas": len(areas), "no_neighbour": [], "tripoints": 0, "tripoints_of_four_or_more": [],
                    "dead_ends": 0}
    rings = _rings(areas)
    e = _edges(rings)
    right, _twice = _neighbours(e)
    rings, report["points_put_in"] = _with_touching_points(rings, e, right)
    if report["points_put_in"]:
        e = _edges(rings)
        right, _twice = _neighbours(e)
    report["edges_drawn_twice"] = _twice
    left = e["area"]
    artificial = ((e["sx"] == e["ex"]) & (np.abs(e["sx"]) == 180 * SCALE)) | \
                 ((e["sy"] == e["ey"]) & (e["sy"] <= -90 * SCALE))
    report["artificial_edges"] = int(np.count_nonzero(artificial))
    keep = ~artificial & (right != left) & ((right < 0) | (left < right))

    seas = list(seas)
    if seas:
        water_edges, water_owner = cs.edge_lines([g for _r, g, _rank in seas])
        water_tree = shapely.STRtree(water_edges)
        water_ids = np.arange(len(seas), dtype=np.intp)
        detail = {w: (seas[w][2], float(shapely.area(seas[w][1]))) for w in range(len(seas))}
        allowed = {w: 1.0 for w in range(len(seas))}
    if near is not None:
        shapely.prepare(near)

    # Each ring cut into lines of one neighbour; a line with none cut where it leaves the sea or its sea changes.
    ways_c: list[np.ndarray] = []
    ways_side: list[tuple[str, str]] = []

    def add(c: np.ndarray, sides: tuple[str, str]) -> None:
        if near is not None:
            g = shapely.LineString(c)
            if not shapely.contains(near, g):
                for p in cs._lines(shapely.line_merge(shapely.intersection(g, near))):
                    pc = shapely.get_coordinates(p)
                    if len(pc) >= 2:
                        ways_c.append(pc)
                        ways_side.append(sides)
                return
        ways_c.append(c)
        ways_side.append(sides)

    ring_at = _offsets(np.bincount(e["ring"])) if len(e["ring"]) else np.zeros(1, dtype=np.intp)
    for r in range(len(ring_at) - 1):
        lo, hi = int(ring_at[r]), int(ring_at[r + 1])
        if not keep[lo:hi].any():
            continue
        n = hi - lo
        lab = right[lo:hi]
        area = areas[int(left[lo])][0]
        for s, t in _runs(lab, keep[lo:hi]):
            idx = lo + np.arange(s, t) % n
            c = np.concatenate([np.stack([e["sx"][idx], e["sy"][idx]], axis=1),
                                [[e["ex"][idx[-1]], e["ey"][idx[-1]]]]]).astype(np.float64) / SCALE
            other = int(lab[s % n])
            if other >= 0:
                add(c, (area["id"], areas[other][0]["id"]))
                continue
            labels = cs.step_waters(c, allowed, water_tree, water_owner, water_ids, detail) if seas \
                else np.full(len(c) - 1, -1, dtype=np.intp)
            for p, q, w in _outside_parts(c, labels, gap_m, sea_km):
                part = c[p:q + 1]
                add(part, (area["id"], seas[w][0]["id"] if w >= 0 else ""))
                if w < 0:
                    report["no_neighbour"].append({"area": area.get("name") or area["id"],
                                                   "from": [round(float(part[0][0]), 7), round(float(part[0][1]), 7)],
                                                   "to": [round(float(part[-1][0]), 7), round(float(part[-1][1]), 7)],
                                                   "km": round(float(cs._along(part)[-1]), 2)})

    n = len(ways_c)
    counts_ = np.array([len(c) for c in ways_c], dtype=np.intp)
    xy = np.concatenate(ways_c) if n else np.zeros((0, 2))
    ways = Ways(np.arange(1, n + 1, dtype=np.int64),
                [{"kind": "border", "class": "border", "sides": s} for s in ways_side], _offsets(counts_),
                np.rint(xy[:, 0] * SCALE).astype(np.int64), np.rint(xy[:, 1] * SCALE).astype(np.int64))
    settings = {**cfg, "tolerance_m": float(rules.get("tolerance_m", 10))}
    net = build_network(ways, rules, settings, network_type="borders-")
    net.link_feature = net.link_left.copy()
    net.way_count = np.zeros(net.links, dtype=np.int32)
    net.way_ids = np.zeros(0, dtype=np.int64)

    # A junction of three or more links is a tripoint.
    kind = net.junction_kind.copy()
    kind[net.junction_count >= 3] = TRIPOINT
    net = replace(net, junction_kind=kind.astype(np.uint8))
    name_of_fid = {r["id"]: r.get("name") or r["id"] for r, _g in areas}
    name_of_fid.update({r["id"]: r.get("name") or r["id"] for r, _g, _rank in seas})
    look = _looker(net)
    for j in np.flatnonzero(net.junction_count >= 4).tolist():
        around = set()
        for s in look(j + 1):
            for side in (net.link_left, net.link_right):
                f = int(side[abs(s) - 1])
                around.add(name_of_fid[net.feature_ids[f]] if f >= 0 else "")
        report["tripoints_of_four_or_more"].append({"at": [int(net.junction_x[j]) / SCALE,
                                                           int(net.junction_y[j]) / SCALE],
                                                    "areas": sorted(a for a in around if a)})
    report["tripoints"] = int(np.count_nonzero(kind == TRIPOINT))
    report["dead_ends"] = int(np.count_nonzero(kind == DEAD_END))
    lands = {r["id"] for r, _g in areas}
    km = {"land": 0.0, "sea": 0.0, "no_neighbour": 0.0}
    for k in range(net.links):
        r = int(net.link_right[k])
        side = "no_neighbour" if r < 0 else "land" if net.feature_ids[r] in lands else "sea"
        km[side] += int(net.link_length_dm[k]) / 10_000
    report["km"] = {k: round(v, 1) for k, v in km.items()}
    return net, report


# Joining across packs (P5-T1j, design 7) -------------------------------------------------------------------------

def cut_to_coverage(net: Network, coverage) -> tuple[Network, dict]:
    """The network of a regional pack cut to its coverage (P5-T1j, design 7): every link that meets the coverage is
    kept whole, as far as the junction at each of its ends, and every other link is dropped, with its stop points. A
    kept junction outside the coverage that lost a link, or was a dead end, becomes an edge point: its position is a
    real OpenStreetMap point (design 3.1), or the place a merged junction was put, so the core carries on there along
    the same line in the pack that covers the next stretch. Each link not wholly inside the coverage has the flag
    "runs off the coverage". Everything kept keeps its order, numbered afresh. coverage: the coverage's shape, in
    degrees. Returns the network and the counts for network.json."""
    report = {"edge_points": 0, "links_dropped_beyond_the_coverage": 0, "links_off_the_coverage": 0}
    if not net.links:
        return net, report
    shapely.prepare(coverage)
    idx = np.repeat(np.arange(net.links, dtype=np.intp), net.shape_count.astype(np.intp))
    lines = shapely.linestrings(np.stack([net.shape_x, net.shape_y], axis=1).astype(np.float64) / SCALE,
                                indices=idx)
    keep = shapely.intersects(coverage, lines)
    inside = shapely.covers(coverage, lines)
    kept = np.flatnonzero(keep)
    new_link = np.zeros(net.links + 1, dtype=np.int64)
    new_link[kept + 1] = np.arange(1, len(kept) + 1)

    # The junctions the kept links use, in their order; those outside the coverage that lost a link are edge points.
    old_links = net.junction_links.astype(np.int64)
    still = new_link[np.abs(old_links)] != 0
    j_of = np.repeat(np.arange(net.junctions, dtype=np.intp), net.junction_count.astype(np.intp))
    lost = np.bincount(j_of[~still], minlength=net.junctions) > 0
    used = np.zeros(net.junctions + 1, dtype=bool)
    used[net.link_start[kept]] = True
    used[net.link_end[kept]] = True
    used = used[1:]
    j_in = shapely.covers(coverage, shapely.points(net.junction_x.astype(np.float64) / SCALE,
                                                   net.junction_y.astype(np.float64) / SCALE))
    kind = net.junction_kind.copy()
    edge = used & ~j_in & (lost | (kind == DEAD_END))
    kind[edge] = EDGE
    j_kept = np.flatnonzero(used)
    new_j = np.zeros(net.junctions + 1, dtype=np.int64)
    new_j[j_kept + 1] = np.arange(1, len(j_kept) + 1)
    sign = np.sign(old_links)
    j_links = (sign * new_link[np.abs(old_links)])[still & used[j_of]].astype(np.int32)
    j_count = np.bincount(j_of[still & used[j_of]], minlength=net.junctions)[j_kept].astype(np.int32)

    flags = net.link_flags[kept] | np.where(inside[kept], 0, OFF_COVERAGE).astype(np.uint8)
    partner = net.link_partner[kept].astype(np.int64)
    s_take = np.repeat(keep, net.shape_count.astype(np.intp))
    w_take = np.repeat(keep, net.way_count.astype(np.intp))
    stop_keep = new_link[net.stop_link.astype(np.int64)] != 0
    main = net.junction_main[j_kept].astype(np.int64)
    out = replace(
        net,
        junction_x=net.junction_x[j_kept], junction_y=net.junction_y[j_kept], junction_kind=kind[j_kept],
        junction_count=j_count, junction_links=j_links,
        link_start=new_j[net.link_start[kept]].astype(np.int32), link_end=new_j[net.link_end[kept]].astype(np.int32),
        link_name=net.link_name[kept], link_ref=net.link_ref[kept], link_kind=net.link_kind[kept],
        link_class=net.link_class[kept], link_flags=flags.astype(np.uint8), link_feature=net.link_feature[kept],
        link_length_dm=net.link_length_dm[kept], link_leave=net.link_leave[kept],
        link_arrive=net.link_arrive[kept], link_partner=new_link[partner].astype(np.int32),
        shape_count=net.shape_count[kept], shape_x=net.shape_x[s_take], shape_y=net.shape_y[s_take],
        way_count=net.way_count[kept], way_ids=net.way_ids[w_take],
        stop_link=new_link[net.stop_link[stop_keep].astype(np.int64)].astype(np.int32),
        stop_along_dm=net.stop_along_dm[stop_keep], stop_category=net.stop_category[stop_keep],
        stop_words=net.stop_words[stop_keep], stop_feature=net.stop_feature[stop_keep],
        stop_length_dm=net.stop_length_dm[stop_keep],
        junction_main=new_link[main].astype(np.int32), junction_water=net.junction_water[j_kept],
        link_left=net.link_left[kept], link_right=net.link_right[kept], link_to=net.link_to[kept],
        junction_ref=net.junction_ref[j_kept], junction_name=net.junction_name[j_kept])
    report["edge_points"] = int(np.count_nonzero(edge))
    report["links_dropped_beyond_the_coverage"] = int(net.links - len(kept))
    report["links_off_the_coverage"] = int(np.count_nonzero(~inside[kept]))
    return out, report


def ends_on_the_180_line(net: Network) -> tuple[Network, dict]:
    """In a pack with no coverage, the world: each dead end on the 180 degree line is an edge point (P5-T1j). The
    areas are cut along the line (AD-17), so a border or coast that crosses it ends there on both sides, at the same
    latitude; the core carries on from one to the other as from a regional pack's edge, the line's two longitudes
    being one."""
    on_line = (net.junction_kind == DEAD_END) & (np.abs(net.junction_x.astype(np.int64)) == 180 * SCALE)
    if not on_line.any():
        return net, {"edge_points": 0}
    kind = net.junction_kind.copy()
    kind[on_line] = EDGE
    return replace(net, junction_kind=kind), {"edge_points": int(np.count_nonzero(on_line))}


def places_within(report: dict, coverage) -> dict:
    """network.json's lists of places (each a dictionary with "at", its longitude and latitude) with only those within
    the coverage, as the pack beside this one lists the rest (P5-T1j); unchanged where coverage is None, the world."""
    if coverage is None:
        return report
    shapely.prepare(coverage)

    def within(value):
        if isinstance(value, dict):
            return {k: within(v) for k, v in value.items()}
        if isinstance(value, list) and value and all(isinstance(v, dict) and "at" in v for v in value):
            at = np.array([v["at"] for v in value], dtype=np.float64)
            keep = shapely.covers(coverage, shapely.points(at[:, 0], at[:, 1]))
            return [within(v) for v, k in zip(value, keep.tolist()) if k]
        return value

    return within(report)


def at_the_edge(net: Network, coverage) -> tuple[Network, dict]:
    """The network cut to the coverage with edge points where it leaves (a regional pack), or with edge points on the
    180 degree line (coverage None, the world)."""
    return cut_to_coverage(net, coverage) if coverage is not None else ends_on_the_180_line(net)


def _finish_report(report: dict) -> dict:
    report["not_placed"] = dict(sorted(report["not_placed"].items()))
    report["not_placed_near"].sort(key=lambda p: (p["category"], p["at"]))
    return report


def stop_words_of(net: Network, stop: int) -> str:
    """A stop point's words (numbered from 0), or ""."""
    w = int(net.stop_words[stop])
    return net.names[w] if w >= 0 else ""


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
    look = _looker(net)
    out = []
    seen = set()
    for p, ln in zip(left.tolist(), right.tolist()):
        j = int(dead[p]) + 1
        if j in seen or net.link_start[ln] == j or net.link_end[ln] == j:
            continue
        seen.add(j)
        mine = [abs(s) for s in look(j)]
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
    stops = defaultdict(int)
    for k in net.stop_category.tolist():
        stops[STOP_CATEGORIES[k]] += 1
    return {"junctions": net.junctions, "links": net.links, "junctions_by_kind": dict(sorted(kinds.items())),
            "stop_points_by_category": dict(sorted(stops.items())),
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
    head = {"about": f"The {kind} network (P5-T1c and P5-T1d, docs/plan/p5-t1-design.md 4, 5 and 6.2). Junctions "
                     "and links are numbered from 1; a junction's links are in clockwise order (a roundabout's in the "
                     "order the traffic goes), + where the link starts there and - where it ends; a link's partner "
                     "is the other carriageway of its dual carriageway, 0 for none; positions in ten-millionths of a "
                     "degree; lengths in decimetres; bearings in tenths of a degree. Stop points (P5-T1e) are in "
                     "order of link, distance along it from its start and category; their words and features are "
                     "indexes into names and feature_ids, -1 for none; a bridge's or tunnel's length, else 0. Each "
                     "junction's main river is a confluence's (P5-T1f), a link number, 0 for none; its water is the "
                     "sea or lake a mouth reaches, an index into feature_ids, -1 for none; on the coastline, the "
                     "river whose mouth it is. A waterway link that flows runs downstream. A link's left and right "
                     "are the areas either side of it in its own direction, indexes into feature_ids, -1 for none: "
                     "a coast link (P5-T1g) has its land on the left and its sea on the right; a border link "
                     "(P5-T1h) its area on the left and its neighbour or sea on the right.",
            "type": kind, "junctions": net.junctions, "links": net.links, "names": net.names, "kinds": net.kinds,
            "classes": list(CLASSES), "junction_kinds": list(JUNCTION_KINDS), "flags": FLAG_WORDS,
            "feature_ids": net.feature_ids, "rings_with_no_junction": net.rings,
            "stop_points": net.stops, "stop_categories": list(STOP_CATEGORIES)}
    save_columns(folder, f"network-{kind}", head, net.columns(), claim)


def load_network(folder: Path, kind: str) -> Network:
    head, cols = load_columns(folder, f"network-{kind}")
    return Network(**cols, names=head["names"], kinds=head["kinds"], feature_ids=head["feature_ids"],
                   rings=head.get("rings_with_no_junction", 0))


# The stage ------------------------------------------------------------------------------------------------------

class _JsonStream:
    """A JSON file read a chunk at a time, its top-level object's values taken one by one, and the items of a large
    array or object among them one by one, so England's 1 GB features.json or 550 MB crossings.json is never held
    whole, as text or as Python objects (P5-T1la)."""

    CHARS = 1 << 24

    def __init__(self, path: Path):
        self.f = open(path, encoding="utf-8")
        self.buf, self.pos, self.eof = "", 0, False
        self.dec = json.JSONDecoder()

    def close(self) -> None:
        self.f.close()

    def _more(self) -> bool:
        if self.eof:
            return False
        got = self.f.read(self.CHARS)
        if not got:
            self.eof = True
            return False
        self.buf = self.buf[self.pos:] + got
        self.pos = 0
        return True

    def peek(self) -> str:
        while True:
            while self.pos < len(self.buf) and self.buf[self.pos] in " \t\r\n":
                self.pos += 1
            if self.pos < len(self.buf):
                return self.buf[self.pos]
            if not self._more():
                return ""

    def take(self, ch: str) -> None:
        if self.peek() != ch:
            raise ValueError(f"{self.f.name}: expected {ch!r} at {self.pos}.")
        self.pos += 1

    def value(self):
        """The next value: an object, array or string, which end where they say, so a chunk's end is never taken for
        the value's."""
        self.peek()
        while True:
            try:
                v, end = self.dec.raw_decode(self.buf, self.pos)
                self.pos = end
                return v
            except json.JSONDecodeError:
                if not self._more():
                    raise

    def items(self):
        """The items of the array or object that comes next: for an array each item, for an object each (key,
        value)."""
        opening = self.peek()
        closing = {"[": "]", "{": "}"}[opening]
        self.take(opening)
        if self.peek() == closing:
            self.pos += 1
            return
        while True:
            if opening == "{":
                key = self.value()
                self.take(":")
                yield key, self.value()
            else:
                yield self.value()
            if self.peek() == ",":
                self.pos += 1
                continue
            self.take(closing)
            return

    def top(self, wanted: set[str]):
        """(key, items) for each of the top-level object's keys in wanted, items being an iterator to take before
        the next; every other key's value read whole and passed over."""
        self.take("{")
        if self.peek() == "}":
            return
        while True:
            key = self.value()
            self.take(":")
            if key in wanted:
                yield key, self.items()
            else:
                self.value()
            if self.peek() == ",":
                self.pos += 1
                continue
            self.take("}")
            return


def json_items(path: Path, key: str):
    """Each item of the top-level object's array or object key, one at a time (_JsonStream)."""
    stream = _JsonStream(Path(path))
    try:
        for _key, items in stream.top({key}):
            yield from items
    finally:
        stream.close()


def load_layers(folder: Path, layers: set[str]) -> tuple[list[dict], list]:
    """features.load_layers's records and shapes of the named layers, the same, without features.json ever held
    whole (P5-T1la)."""
    keep: dict[int, dict] = {}
    stream = _JsonStream(Path(folder) / "features.json")
    records, geoms = [], []
    try:
        for key, items in stream.top({"records", "shapes"}):
            if key == "records":
                for i, r in enumerate(items):
                    if r.get("layer") in layers:
                        keep[i] = r
            else:
                with open(Path(folder) / "shapes.wkb", "rb") as f:
                    for i, (a, n) in enumerate(items):
                        r = keep.get(i)
                        if r is not None:
                            f.seek(a)
                            records.append(r)
                            geoms.append(shapely.from_wkb(f.read(n)))
    finally:
        stream.close()
    return records, geoms


CROSSING_KINDS = ("bridge", "tunnel", "culvert", "level crossing")


def crossings_used(folder: Path) -> list[dict]:
    """The line-crossings stage's crossings that name stop points, those _Crossings reads: bridges, tunnels, culverts
    and level crossings where one line crosses another. A pass over the file, keeping only those (P5-T1la)."""
    return [c for c in json_items(Path(folder) / CROSSINGS, "crossings")
            if c.get("kind") in CROSSING_KINDS and c.get("relation") == "crosses"]


def _ways_files(ctx_earlier: dict) -> list[Path]:
    out = []
    for stage in ("osm-streets", "osm-waterways"):
        folder = ctx_earlier.get(stage)
        if folder is not None and (Path(folder) / "ways.json").is_file():
            out.append(Path(folder) / "ways.json")
    return out


def feature_lists(previous: Path, wanted: set[str] | None = None) -> tuple[dict[str, str], dict[str, str]]:
    """Each identifier of the stage before's features, its aliases from the match stage too, to the feature's own;
    and each feature's name. With wanted, only the identifiers in it, and the names of their features (and maybe a
    few more): England has millions of features, and the stage looks up only its points', crossings' and ways'
    (P5-T1la). features.json is read a record at a time."""
    alias_of: dict[str, str] = {}
    own: dict[str, str] = {}
    names: dict[str, str] = {}
    for r in json_items(Path(previous) / "features.json", "records"):
        fid = r["id"]
        hit = wanted is None or fid in wanted
        for a in r.get("aliases") or []:
            if wanted is None or a in wanted:
                alias_of[a] = fid
                hit = True
        if wanted is None or fid in wanted:
            own[fid] = fid
        if hit or fid in names:
            names[fid] = r.get("name") or ""
    alias_of.update(own)
    return alias_of, names


def way_feature_ids(ctx_earlier: dict) -> set[str]:
    """The feature identifiers of the ways.json files way_features reads."""
    out: set[str] = set()
    for path in _ways_files(ctx_earlier):
        out.update(fid for fid, _wids in json_items(path, "ways"))
    return out


def way_features(ctx_earlier: dict, previous: Path, feature_of: dict[str, str] | None = None) -> WayFeatures:
    """The feature of each way number, from the ways.json the osm-streets and osm-waterways stages kept, each
    identifier taken through the match stage's aliases to the one the stage before has (design 3.3). As WayFeatures,
    columns of numbers, as England has millions of ways (P5-T1la)."""
    if feature_of is None:
        feature_of = feature_lists(previous)[0]
    from array import array

    ids, feat = array("q"), array("i")
    fids: dict[str, int] = {}
    for path in _ways_files(ctx_earlier):
        for fid, wids in json_items(path, "ways"):
            now = feature_of.get(fid)
            if now is None:
                continue
            n = fids.setdefault(now, len(fids))
            for w in wids:
                ids.append(int(w))
                feat.append(n)
    return WayFeatures(np.frombuffer(ids, dtype=np.int64), np.frombuffer(feat, dtype=np.int32), list(fids))


WORDS = {"roads": "roads and paths", "railways": "railways", "waterways": "waterways", "coast": "coastline"}


def waters_for_mouths(previous: Path, rules: dict, ranks: dict[str, int]) -> tuple[list, list]:
    """The seas (record, shape, layer rank) and lakes (record, shape) of the stage before, for the mouths."""
    sea_layers = [k for k in rules.get("sea_layers") or () if k in ranks]
    lake_layers = [k for k in rules.get("lake_layers") or () if k in ranks]
    rec, geo = load_layers(Path(previous), set(sea_layers) | set(lake_layers))
    seas = [(r, g, ranks[r["layer"]]) for r, g in zip(rec, geo) if r["layer"] in sea_layers]
    lakes = [(r, g) for r, g in zip(rec, geo) if r["layer"] in lake_layers]
    return seas, lakes


def build_one(ctx, cfg: dict, network_type: str, ways: Ways, point_r: list, way_feature: dict[int, str],
              feature_of: dict[str, str], feature_names: dict[str, str], crossings: list,
              coverage=None) -> tuple[Network, dict]:
    """One network type built, tidied and given its stop points (and for the waterways its confluences and mouths),
    then cut to the coverage with its edge points (P5-T1j), with its part of network.json. It is built from every way
    read, within about 2 kilometres of the coverage, so a junction near the coverage's edge is tidied as the pack
    beside it tidies it."""
    rules = cfg[network_type]
    cut_keys, left_out = left_out_points(point_r) if network_type == "roads" else (None, {})
    net = build_network(ways, rules, cfg, way_feature, network_type, cut_at=cut_keys)
    rec, geo = load_layers(Path(ctx.previous), set(rules.get("feature_layers") or []))
    net, ways, by_near, unfeatured = only_featured(net, ways, rules, cfg, way_feature, network_type, rec, geo,
                                                   float(cfg.get("feature_m", 5)))
    del rec, geo
    places: dict = {}
    if network_type == "waterways":
        ranks = {k: v.rank for k, v in ctx.pack.layers.items()}
        seas, lakes = waters_for_mouths(Path(ctx.previous), rules, ranks)
        net, places = rivers_meet(net, rules, seas, lakes)
    else:
        minis = mini_roundabouts(point_r, Path(ctx.previous), cfg, ctx.earlier.get("osm-areas")) \
            if network_type == "roads" else []
        net, places = tidy(net, cfg, minis, network_type)
        if network_type == "roads":
            net, places["motorway_junctions_numbered"] = motorway_junctions(net, point_r)
            net, places["roads_left_out"] = mark_left_out(net, left_out)
    net, stops = stop_points(net, network_type, ways, point_r, cfg, crossings, feature_of, feature_names)
    net, edges = at_the_edge(net, coverage)
    places, stops = places_within(places, coverage), places_within(stops, coverage)
    stops["placed"] = {c: int(np.count_nonzero(net.stop_category == i)) for i, c in enumerate(STOP_CATEGORIES)}
    if "confluences" in places:
        places["confluences"] = int(np.count_nonzero(net.junction_kind == CONFLUENCE))
    near = places_within({"near": dead_ends_near_a_link(net, float(cfg.get("near_dead_end_m", 3)))}, coverage)["near"]
    c = counts(net)
    c.update(edges)
    c["links_given_a_feature_by_nearness"] = by_near
    if rules.get("only_with_feature"):
        c["links_left_out_with_no_feature"] = unfeatured
    c["dead_ends_near_a_link"] = len(near)
    c["tagged_points"] = sum(1 for _r, g in point_r if g.geom_type == "Point")
    c.update({k: len(v) if isinstance(v, list) else v for k, v in places.items() if not isinstance(v, dict)})
    c["stop_points"] = net.stops
    return net, {"counts": c, "dead_ends_near_a_link": near, **places, "stop_points": stops}


def run(ctx) -> None:
    cfg = settings_for(ctx.settings)
    coverage = _coverage(ctx)
    ctx.progress.line("Reading every road, street, path, railway line, river, canal and stream of the network within "
                      "the coverage again, unsimplified, with the points that mark bus stops, crossings and stations."
                      if coverage is not None else
                      "Reading every road, railway line and river of the network in the whole world, unsimplified, "
                      f"{4 ** WORLD_READING_LEVEL} reading boxes, with the points that mark stations.")
    out = osm_source.run_reading(ctx, "network", {"network": cfg},
                                 world_level=WORLD_READING_LEVEL)
    by_type, point_r = load_read(out)
    ctx.progress.line(f"Read {len(by_type['roads'].ids):,} roads, streets and paths, "
                      f"{len(by_type['railways'].ids):,} railway lines, {len(by_type['waterways'].ids):,} rivers, "
                      f"canals and streams, and {len(point_r):,} tagged points.")

    # Only the features the stage looks up: its points', its crossings' and its ways' (P5-T1la).
    crossings = []
    folder = ctx.earlier.get("line-crossings")
    if folder is not None and (Path(folder) / CROSSINGS).is_file():
        crossings = crossings_used(Path(folder))
    if not crossings:
        ctx.progress.line("With no line-crossings stage before, bridges are not named by what they go over.")
    looked_up = {r["id"] for r, _g in point_r}
    looked_up.update(c[k] for c in crossings for k in ("a", "b", "by") if c.get(k))
    way_fids = way_feature_ids(ctx.earlier)
    feature_of, feature_names = feature_lists(Path(ctx.previous), looked_up | way_fids)
    way_feature = way_features(ctx.earlier, Path(ctx.previous), feature_of)
    feature_of = {k: v for k, v in feature_of.items() if k in looked_up}
    del way_fids, looked_up

    report: dict = {}
    nets: dict[str, Network] = {}
    for network_type in NETWORK_TYPES:
        ctx.check_switch(f"the {WORDS[network_type]} network")
        ways = by_type.pop(network_type)
        ctx.progress.line(f"The {WORDS[network_type]}: {len(ways.ids):,} ways with {len(ways.x):,} points. Finding "
                          "the junctions where they share points, tidying the awkward places, and putting the stop "
                          "points on their links.")
        net, report[network_type] = build_one(ctx, cfg, network_type, ways, point_r, way_feature, feature_of,
                                              feature_names, crossings, coverage)
        del ways
        save_network(ctx.folder, network_type, net, ctx.claim)
        say_network(ctx, cfg, network_type, report[network_type])
        if network_type == "waterways":
            nets[network_type] = net
        del net

    ctx.check_switch("the coastline network")
    coast = coast_of_pack(ctx, cfg, nets.pop("waterways", None))
    if coast is not None:
        net, report["coast"] = coast
        save_network(ctx.folder, "coast", net, ctx.claim)
        say_network(ctx, cfg, "coast", report["coast"])
        del net

    for network_type, net, part in borders_of_pack(ctx, cfg):
        report[network_type] = part
        save_network(ctx.folder, network_type, net, ctx.claim)
        say_network(ctx, cfg, network_type, part)
        del net

    # The relationships too, when there are any: in a pack the network stage comes after the relationships stage and
    # just before the writing stage, which reads them from the stage before it.
    for name in ("features.json", "shapes.wkb", REL_FILE):
        if name == REL_FILE and not (Path(ctx.previous) / name).is_file():
            continue
        features.keep_file(Path(ctx.previous) / name, ctx.claim(Path(ctx.folder) / name))
    points = sorted(({**r, "at": [round(g.x, 7), round(g.y, 7)]} for r, g in point_r if g.geom_type == "Point"),
                    key=lambda r: r["id"])
    ctx.claim(Path(ctx.folder) / POINTS).write_text(
        json.dumps({"about": "The tagged points read for stop points and junctions of their own (P5-T1d, P5-T1e).",
                    "points": points}, ensure_ascii=False, separators=(",", ":"), sort_keys=True),
        encoding="utf-8", newline="\n")
    ctx.claim(Path(ctx.folder) / REPORT).write_text(
        json.dumps(report, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8", newline="\n")


WORLD_READING_LEVEL = 4   # a pack with no coverage stage, the world, reads 256 reading boxes of 22.5 by 11.25 degrees


def _coverage(ctx):
    """The coverage's shape, or None for a pack with no coverage stage, the world."""
    if ctx.earlier.get("coverage") is None:
        return None
    return osm_source.coverage_of(ctx).shape


def _near(ctx):
    """The coverage widened as every reading box is, or None for a pack with no coverage stage, the world."""
    coverage = _coverage(ctx)
    if coverage is None:
        return None
    return shapely.buffer(coverage, osm_source.NEAR_DEG, quad_segs=2)


def borders_of_pack(ctx, cfg: dict):
    """The borders of each administrative layer of network.yaml's borders that the pack holds (P5-T1h), from the
    stage before's areas, within the coverage widened as every reading box is: for each, (network type, network, its
    part of network.json), one layer at a time, so only one layer's borders are held at once."""
    rules = cfg["borders"]
    layers = ctx.pack.layers
    mine = [k for k in rules.get("layers") or () if k in layers]
    if not mine:
        ctx.progress.line("No borders networks: the pack has no countries, regions, counties, districts or parishes.")
        return
    sea_layers = [k for k in rules.get("sea_layers") or () if k in layers]
    rec, geo = load_layers(Path(ctx.previous), set(sea_layers))
    seas = [(r, g, layers[r["layer"]].rank) for r, g in zip(rec, geo)]
    del rec, geo
    near, coverage = _near(ctx), _coverage(ctx)
    for layer in mine:
        network_type = f"borders-{layer}"
        ctx.check_switch(f"the borders of the {layers[layer].name}")
        rec, geo = load_layers(Path(ctx.previous), {layer})
        areas = [(r, g) for r, g in zip(rec, geo) if g is not None and not g.is_empty]
        del rec, geo
        ctx.progress.line(f"The borders of the {layers[layer].name}: {len(areas):,} areas, joined where they share "
                          "their outlines, cut where three or more areas meet, the sea counted as one.")
        net, report = borders(areas, seas, cfg, near)
        net, edges = at_the_edge(net, coverage)
        report = places_within(report, coverage)
        report["tripoints"] = int(np.count_nonzero(net.junction_kind == TRIPOINT))
        report["dead_ends"] = int(np.count_nonzero(net.junction_kind == DEAD_END))
        c = counts(net)
        c.update(edges)
        for key in ("areas", "tripoints", "dead_ends", "edges_drawn_twice", "points_put_in", "artificial_edges"):
            c[key] = report[key]
        c["no_neighbour"] = len(report["no_neighbour"])
        c["km_by_side"] = report["km"]
        yield network_type, net, {"counts": c, "layer": layer, "name": layers[layer].name, **report}


def coast_of_pack(ctx, cfg: dict, waterways: Network | None) -> tuple[Network, dict] | None:
    """The coastline of the pack (P5-T1g), from the stage before's land areas and sea, within the coverage widened
    as every reading box is; None, said in the log, where the pack has no land layer of the coast's or no sea."""
    from mapdata import parallel
    from mapdata.stages.relationships import sea_and_land

    rules = cfg["coast"]
    layers = ctx.pack.layers
    land_layers = [k for k in rules.get("land_layers") or () if k in layers]
    outline_layers = sea_and_land(layers)[0]
    if not land_layers or not outline_layers:
        ctx.progress.line("No coastline network: the pack has no countries, regions or counties, or no sea.")
        return None
    sea_layers = [k for k in (cfg.get("waterways") or {}).get("sea_layers") or () if k in layers]
    ctx.progress.line(f"The coastline: the coast of the {', '.join(layers[k].name for k in land_layers)}, "
                      "where it meets the sea, cut where a border reaches it and at each river's mouth.")
    rec, geo = load_layers(Path(ctx.previous), set(land_layers) | set(outline_layers) | set(sea_layers))
    lands = [(r, g) for r, g in zip(rec, geo) if r["layer"] in land_layers]
    outline = [g for r, g in zip(rec, geo) if r["layer"] in outline_layers]
    seas = [(r, g, layers[r["layer"]].rank) for r, g in zip(rec, geo) if r["layer"] in sea_layers]
    del rec, geo
    near = _near(ctx)
    with parallel.pool(ctx.workers) as executor:
        net, report = coastline(lands, outline, seas, cfg, waterways, near, executor)
    coverage = _coverage(ctx)
    net, edges = at_the_edge(net, coverage)
    report = places_within(report, coverage)
    c = counts(net)
    c.update(edges)
    for key in ("tripoints", "mouths", "mouths_not_on_the_coast", "dead_ends"):
        c[key] = len(report[key])
    for key in ("areas", "ends_joined", "ends_joined_most_metres", "sea_changes"):
        c[key] = report[key]
    return net, {"counts": c, **report}


def say_network(ctx, cfg: dict, network_type: str, report: dict) -> None:
    """The build log's lines for one network type, plain sentences for a screen reader (DMT-2)."""
    c = report["counts"]
    k = c["junctions_by_kind"]
    say = ctx.progress.line
    if "links_dropped_beyond_the_coverage" in c:
        say(f"Cut to the coverage: {c['links_dropped_beyond_the_coverage']:,} links beyond it left out, and "
            f"{c['links_off_the_coverage']:,} that run off it kept as far as their next junction, which is one of "
            f"{c['edge_points']:,} edge points, where travel carries on in the pack beside this one.")
    elif c.get("edge_points"):
        say(f"{c['edge_points']:,} edge points on the 180 degree line, where travel carries on over the line.")
    if network_type.startswith("borders-"):
        km = c["km_by_side"]
        say(f"The borders of the {report['name']}: {c['links']:,} links and {c['junctions']:,} junctions: "
            f"{c['tripoints']:,} tripoints, where three or more areas meet or a border reaches the coast, "
            f"{k.get('name change point', 0):,} name change points, where the sea changes or round an island, and "
            f"{c['dead_ends']:,} dead ends.")
        say(f"{km['land']:,.0f} km of border between two of its {c['areas']:,} areas, {km['sea']:,.0f} km on the sea, "
            f"and {km['no_neighbour']:,.0f} km with no area beside it, in {c['no_neighbour']:,} lines, as at the "
            f"edge of the pack's areas. {c['points_put_in']:,} points put into a neighbour's outline where it ran "
            f"past them, and {c['edges_drawn_twice']:,} edges where two areas overlap. Each is listed in {REPORT}.")
        return
    if network_type == "coast":
        rules = cfg["coast"]
        say(f"The coastline network: {c['links']:,} links and {c['junctions']:,} junctions: {c['tripoints']:,} "
            f"where a border reaches the coast, {c['mouths']:,} river mouths, {k.get('name change point', 0):,} "
            f"name change points, where the sea changes or round an island, and {c['dead_ends']:,} dead ends.")
        say(f"{c['km_by_class'].get('coast', 0):,.0f} km of coast, of {c['areas']:,} areas. {c['ends_joined']:,} "
            f"places where two areas' coasts end near each other joined, the furthest apart "
            f"{c['ends_joined_most_metres']:g} metres. {c['mouths_not_on_the_coast']:,} mouths of rivers or canals "
            f"on the sea are not within {rules.get('mouth_m', 100)} metres of the coast. Each is listed in "
            f"{REPORT}.")
        return
    say(f"The {WORDS[network_type]} network: {c['links']:,} links and {c['junctions']:,} junctions: "
        f"{k.get('junction', 0):,} where three or more links meet, {k.get('dead end', 0):,} dead ends, "
        f"{k.get('name change point', 0):,} name change points.")
    if network_type == "roads":
        say("Links by class: " + ", ".join(f"{c['links_by_class'].get(n, 0):,} {n}, "
                                           f"{c['km_by_class'].get(n, 0):,.0f} km" for n in CLASSES[:3]) + ".")
        say(f"Awkward places: {c['roundabouts']:,} roundabouts made one junction each, "
            f"{c['mini_roundabouts']:,} mini roundabouts, {c['pairs']:,} pairs of carriageways, "
            f"{c['merged_junctions']:,} merged junctions. Kept as they are: {c['large_rings_kept']:,} rings "
            f"over {cfg.get('roundabout_m', 120)} metres across, {c['roundabouts_not_closed']:,} roundabouts "
            f"that do not close, and {c['merges_stopped']:,} merges that would make a junction over "
            f"{cfg.get('group_m', 50)} metres across. Each is listed in {REPORT}.")
    elif network_type == "railways":
        say(f"{c['km_by_class'].get('railway', 0):,.0f} km of line. {c['pairs']:,} lines drawn as two tracks "
            f"paired, {c['merged_junctions']:,} merged junctions, {c['merges_stopped']:,} merges stopped at "
            f"{cfg.get('group_m', 50)} metres across. Each is listed in {REPORT}.")
    else:
        by = report["main_river_by"]
        say(f"{c['km_by_class'].get('waterway', 0):,.0f} km of waterway, {c['links_by_flag']['flows']:,} links that "
            f"flow. {c['confluences']:,} confluences, whose main river is the one of the same name at "
            f"{by['name']:,}, the larger at {by['size']:,} and the longer at {by['length']:,}. {c['mouths']:,} "
            f"mouths, each with its sea or lake. {c['ends_not_mouths']:,} downstream ends are not mouths; "
            f"{len(report['ends_not_mouths_listed']):,} of them, rivers, are listed in {REPORT}, with "
            f"{c['drawn_against_each_other']:,} places where two waterways are drawn against each other.")
    stops = report["stop_points"]
    left = sum(stops["not_placed"].values())
    placed = ", ".join(f"{v:,} {n}" for n, v in stops["placed"].items() if v) or "none"
    say(f"Stop points: {c['stop_points']:,}: {placed}. {stops['named_by_a_crossing']:,} named by what crosses them. "
        f"{left:,} not placed; each is counted in {REPORT}.")
    say(f"{c['links_with_a_feature']:,} links belong to a feature of the pack. {c['dead_ends_near_a_link']:,} dead "
        f"ends are within {cfg.get('near_dead_end_m', 3)} metres of another link; they are listed in {REPORT}.")
