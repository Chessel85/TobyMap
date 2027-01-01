"""The store over the installed packs: "where am I" and Nearby (P1-T5).

* at(lat, lon): every area at a point, from every layer, whatever the zoom
  (ANN-7), most specific first: by rank (a higher rank is more specific, such
  as a county above a country), then smallest area first (LOC-2).
* nearby(lat, lon, radius_m): the areas within a radius, each with its
  nearest point, and the distance and bearing to it (INF-3, INF-7).
* feature(id): a feature record by its identifier.

Several packs may be open together (P4-T3a, AD-14, mapcore/store/packs_combined.py): regional packs first,
the finest coverage first, then the world pack. Inside a regional pack's covered pack tiles it answers for its
layers, and the world pack's features of those layers are left out there, for where am I, Nearby, the places
near a point, and Crossed and passed. Elsewhere, and for every other layer, the world pack answers, and nothing
is said about missing detail (PLT-4). A feature both packs hold, by the same identifier, is given once.

A feature both packs hold is one feature (P4-T3b): feature(), relationships() and every Area the store gives
merge its records, the whole feature's record first (mapcore/store/packs_combined.py), so Within, Contains and
Bordering give one Hampshire, and a parish only the regional pack holds sits under the world pack's county. An
identifier a regional feature had before matching, kept as an alias, finds it too.

Search reads every pack's search records (P4-T3c), and a feature several packs found is one result, described by
the pack holding the whole feature, with the best match and the greatest importance any pack gives it (_one_result).

A damaged record is noted in `problems` and the store carries on without it
(NFR-4).

Exact shapes are used for an area up to NEAR_EXACT_M away. Further away the
simplified drawing shapes are used when the pack has them, because a few
hundred metres of difference matters little against a distance of hundreds of
kilometres. An area the drawing shapes left out for being small uses its exact
shapes within the search box.
"""
from __future__ import annotations

import gc
import heapq
import itertools
import math
import threading
from dataclasses import dataclass, field, replace

import numpy as np

from mapcore import memory
from mapcore import names as names_mod
from mapcore import search
from mapcore.describe import say
from mapcore.geo import geodesy
from mapcore.packs import tiles
from mapcore.packs.pack import DamagedRecord, Pack
from mapcore.packs.table import box_centre as box_centre_of
from mapcore.store import contents
from mapcore.store.packs_combined import coverage_of, detail_order, merge_records, merge_relationships
from mapcore.store.contents import TREE_LAYERS, special_kind  # noqa: F401 (special_kind is used by the session)
from mapcore.store.cache import TileCache, TileData
from mapcore.store.network import Networks
from mapcore.store.projection import Flat

NEAR_EXACT_M = 50_000.0
NEAR_COARSE_M = 50_000.0   # from this Nearby radius on, the drawing shapes may be used near you too (P4-T3h)
DRAWN_SHARE = 0.02   # nearest_many reads the coarsest drawing level whose tolerance is at most this share of the distance
VIEW_SHARE = 0.1     # ... or of this share of the view's radius, whichever is more
FIRST_SEARCH_M = 2_000.0   # the first search box for an area's nearest point
SEARCH_GROWTH = 3.0
PART_SKIP_MARGIN = 1.1   # a part whose box is a tenth further than the best point found is not measured
M_PER_DEG_LAT_MIN = 110_574.0  # the shortest degree of latitude, at the equator
JOIN_M = 100.0   # parts of a shared border whose ends are closer than this are one border (P3-T32c)
WATER_GAP_M = 5_000.0   # parts this close, with only water between them, are one border too (P4-T17h)
END_PROBE_M = 300.0   # how far round the end of a shared border is looked at, for what is there (P3-T24f)
PARTED_M = 100.0   # an unnamed island bigger land comes this close to is barely parted from it (P3-T32e)
MAINLAND_KM2 = 1.0   # land with no island, this big within MAINLAND_M of the gap, is a continent's (P3-T32e, DP169)
MAINLAND_M = 1_500.0
FULL_SHARE = 0.995   # a feature is wholly inside an area by its shape with this share inside, as the build's full_share (P4-T17g)
MERGED_KEPT = 4096   # the merged relationships kept, the oldest let go first (P4-T3b)
SAME_PLACE_M = 5.0   # two features of one name and kind whose points are this close are one thing at one place (P4-T17c)
HELD_READ_MOST = 500_000   # held_numbers reads what an area holds only up to this many features (P4-T17q)


@dataclass(frozen=True)
class Area:
    """A feature at a point, with its record (docs/developer/pack-format.md)."""
    pack: int
    number: int
    record: dict
    naming: names_mod.Naming = field(default=names_mod.DEFAULT, compare=False, repr=False)   # the store's (P3-T12a)

    @property
    def id(self) -> str:
        return self.record["id"]

    @property
    def layer(self) -> str:
        return self.record["layer"]

    @property
    def rank(self) -> int:
        return self.record["rank"]

    @property
    def area_km2(self) -> float:
        return self.record["area_km2"]

    @property
    def names(self) -> dict:
        return self.record["names"]

    @property
    def name(self) -> names_mod.Name:
        """The name the Names setting chooses, with its language (P3-T12, mapcore.names)."""
        return self.naming.name_of(self.record)


@dataclass(frozen=True)
class Near:
    """An area near the location: its nearest point, and the distance and
    bearing to it, measured on the ellipsoid. An area the location is inside
    has distance 0, the location as its nearest point, bearing 0 (there
    is no direction to take) and inside True."""
    area: Area
    distance_m: float
    bearing_deg: float
    lat: float
    lon: float
    inside: bool


@dataclass(frozen=True)
class Crossing:
    """A line feature a path crosses (P2-T10a, for Crossed and passed, ANN-2): where
    it is first crossed, and how far along the path that is, measured roughly on
    the mean sphere, which is enough to put the crossings in order."""
    area: Area
    lat: float
    lon: float
    along_m: float


def path_pieces(path) -> list[np.ndarray]:
    """A move's path, (lat, lon) points whose longitudes carry on past the 180 degree
    line, as (lon, lat) arrays that each stay within -180 to 180 degrees.

    Between two points more than 90 degrees of longitude apart the path went over
    a pole, so it is cut there, each side running to the pole on its own meridian.
    """
    import shapely

    pts = np.asarray(path, dtype=np.float64).reshape(-1, 2)[:, ::-1].tolist()
    if len(pts) < 2:
        return []
    runs, current = [], [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        if abs(b[0] - a[0]) > 90.0:
            pole = 90.0 if a[1] + b[1] > 0 else -90.0
            current.append([a[0], pole])
            runs.append(current)
            current = [[b[0], pole], b]
        else:
            current.append(b)
    runs.append(current)
    out = []
    for run in (np.asarray(r) for r in runs):
        if len(run) < 2:
            continue
        line = shapely.LineString(run)
        low, high = math.floor((run[:, 0].min() + 180.0) / 360.0), math.floor((run[:, 0].max() + 180.0) / 360.0)
        for k in range(int(low), int(high) + 1):
            piece = shapely.clip_by_rect(line, -180.0 + 360.0 * k, -90.0, 180.0 + 360.0 * k, 90.0)
            for part in shapely.get_parts(shapely.line_merge(piece) if piece.geom_type == "MultiLineString" else piece):
                c = shapely.get_coordinates(part)
                if len(c) >= 2:
                    c[:, 0] -= 360.0 * k
                    out.append(c)
    return out


@dataclass(frozen=True)
class Found:
    """A search result (P3-T8b): the feature's identifier, English name, layer and importance, its point, the
    description that tells it apart, the name it was found by when not the English (via, else ""), and how
    well it matched (mapcore.search: level and similarity)."""
    pack: int
    id: str
    name: str
    layer: str
    importance: int
    lat: float | None
    lon: float | None
    description: str
    via: str
    level: int
    similarity: float


def _boxes_meet(a, b) -> bool:
    """Whether two boxes (west, south, east, north) share any ground; west greater than east is a box across
    the 180 degree line (AD-17)."""
    if a[3] < b[1] or b[3] < a[1]:
        return False

    def spans(box):
        return [(box[0], box[2])] if box[0] <= box[2] else [(box[0], 180.0), (-180.0, box[2])]

    return any(x0 <= y1 and y0 <= x1 for x0, x1 in spans(a) for y0, y1 in spans(b))


def _grown_boxes(bbox, metres: float) -> list[tuple[float, float, float, float]]:
    """A feature's box (west, south, east, north; west greater than east across the 180 degree line) grown by
    `metres` on every side, as boxes that do not cross the 180 degree line (P3-T10a). Near a pole, or grown
    past half the world, it reaches every longitude."""
    west, south, east, north = bbox
    dlat = metres / M_PER_DEG_LAT_MIN
    s, n = max(-90.0, south - dlat), min(90.0, north + dlat)
    worst = math.cos(math.radians(min(89.9, max(abs(s), abs(n)))))
    dlon = math.degrees(metres / (geodesy.A_M * worst)) if worst > 1e-6 else 360.0
    width = (east - west) % 360.0 if west > east else east - west
    if max(abs(s), abs(n)) >= 89.0 or width + 2 * dlon >= 360.0:
        return [(-180.0, s, 180.0, n)]
    return [(w, s, e, n) for w, e in _intervals(geodesy.wrap_lon(west - dlon), geodesy.wrap_lon(east + dlon))]


def _boxes_reach(boxes: np.ndarray, reach) -> np.ndarray:
    """For an array of boxes (west, south, east, north, west greater than east across the 180 degree line),
    whether each meets any of the boxes in `reach`, none of which crosses the 180 degree line."""
    west, south, east, north = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    crosses = west > east
    out = np.zeros(len(boxes), dtype=bool)
    for w, s, e, n in reach:
        lat_ok = (south <= n) & (north >= s)
        plain = (west <= e) & (east >= w)
        across = (w <= east) | (e >= west)   # the box is [west, 180] and [-180, east]
        out |= lat_ok & np.where(crosses, across, plain)
    return out


def _boxes_in_reach(boxes: np.ndarray, reach) -> np.ndarray:
    """Whether each feature box (west, south, east, north; west greater than east across the 180 degree line) meets
    any of the boxes in reach, none of which crosses the line: the map window's reach (render.window, P4-T17az). The
    boxes are kept in single precision, so their edges are given a little slack."""
    slack = 1e-3
    west, south, east, north = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
    crosses = west > east
    out = np.zeros(len(boxes), dtype=bool)
    for w, s, e, n in reach:
        rows = (south <= n + slack) & (north >= s - slack)
        lon = np.where(crosses, (west <= e + slack) | (east >= w - slack), (west <= e + slack) & (east >= w - slack))
        out |= rows & lon
    return out


def _meet_boxes(box, own) -> list[tuple[float, float, float, float]]:
    """Where a box that does not cross the 180 degree line meets a feature's own box, which may."""
    w, s, e, n = box
    s, n = max(s, own[1]), min(n, own[3])
    if s > n:
        return []
    return [(a, s, b, n) for a, b in _meet([(w, e)], _intervals(own[0], own[2]))]


def _in_box(lat: float, lon: float, box) -> bool:
    west, south, east, north = box
    if not south <= lat <= north:
        return False
    return west <= lon <= east if west <= east else (lon >= west or lon <= east)


UNPARISHED_PREFIX = "unparished:"   # the id of land in no parish: said and searched for nowhere (P5-T8a, DP243)


def _within(row: list, near: tuple[float, float, float]) -> bool:
    """Whether a search row's point is within near's distance of near's point, on the mean sphere, which is
    close enough to narrow a search (SRB-2)."""
    lat, lon = row[search.LAT], row[search.LON]
    if lat is None:
        return False
    plat, plon, metres = near
    return search.sphere_m(plat, plon, lat, row[search.LON]) <= metres


@dataclass(frozen=True)
class Passed:
    """Something a move went over or near (P2-T5, ANN-2, architecture 7.5): a line it
    crossed ("crossed"), an area it entered and left with neither end in it ("passed
    over"), or a point within the passed nearby distance of the path ("passed"). lat
    and lon are where: the crossing, the last point of the path in the area, or the
    point itself. closest_m is the least distance from the path; along_m how far along
    the path that is, which puts the list in order."""
    area: Area
    kind: str
    lat: float
    lon: float
    closest_m: float
    along_m: float


STEP_ENTRIES = 64   # a search along a path hands back after this many features of a pack tile (P4-T17bf)


def _run_steps(steps, cancelled=None):
    """Run a generator of steps, such as Store.along_path_steps, to its end, and give its return value. `cancelled`,
    when given, is asked at each step, and when it says yes the run stops with Cancelled."""
    while True:
        try:
            next(steps)
        except StopIteration as done:
            return done.value
        if cancelled is not None and cancelled():
            steps.close()
            raise Cancelled()


class Cancelled(Exception):
    """A search along a path was given up, because a newer move made it out of date."""


class PathRuler:
    """A move's path made ready for measuring along it many times (P5-T13q): its points in radians, and how far
    along it each point is, worked out once. A search along a long path, such as a move round a county's border,
    finds hundreds of crossings, and turning the path into an array again for each one was most of its time."""

    def __init__(self, path):
        self.p = np.radians(np.asarray(path, dtype=np.float64).reshape(-1, 2))
        lat1, lon1, lat2, lon2 = self.p[:-1, 0], self.p[:-1, 1], self.p[1:, 0], self.p[1:, 1]
        self.seg = 2 * np.arcsin(np.sqrt(np.sin((lat2 - lat1) / 2) ** 2
                                         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2))
        self.before = np.concatenate(([0.0], np.cumsum(self.seg)))   # how far along each point is, in radians

    def closest_m(self, lat: float, lon: float) -> tuple[float, float]:
        p = self.p
        # Each segment in a flat view round the point (x east, y north, in radians of the
        # sphere), and the nearest point of each to it.
        q_lat, q_lon = math.radians(lat), math.radians(lon)
        x = ((p[:, 1] - q_lon + math.pi) % (2 * math.pi) - math.pi) * math.cos(q_lat)
        y = p[:, 0] - q_lat
        ax, ay, dx, dy = x[:-1], y[:-1], np.diff(x), np.diff(y)
        length2 = dx * dx + dy * dy
        t = np.clip(-(ax * dx + ay * dy) / np.where(length2 > 0, length2, 1.0), 0.0, 1.0)
        d = np.hypot(ax + t * dx, ay + t * dy)
        k = int(np.argmin(d))
        return float(d[k]) * geodesy.R_MEAN_M, float(self.before[k] + t[k] * self.seg[k]) * geodesy.R_MEAN_M

    def along_many(self, lats, lons, cells: int = 200_000) -> np.ndarray:
        """How far along the path the nearest point to each of many points is, in metres: closest_m's second
        value for each, worked out together, as many points at a time as keep each array under `cells` numbers,
        so a long path never needs much memory, as in the browser."""
        lats = np.radians(np.asarray(lats, dtype=np.float64))
        lons = np.radians(np.asarray(lons, dtype=np.float64))
        out = np.empty(len(lats))
        p = self.p
        chunk = max(1, min(64, cells // max(1, len(p))))
        for i in range(0, len(lats), chunk):
            q_lat, q_lon = lats[i:i + chunk, None], lons[i:i + chunk, None]
            x = ((p[None, :, 1] - q_lon + math.pi) % (2 * math.pi) - math.pi) * np.cos(q_lat)
            y = p[None, :, 0] - q_lat
            ax, ay, dx, dy = x[:, :-1], y[:, :-1], np.diff(x, axis=1), np.diff(y, axis=1)
            length2 = dx * dx + dy * dy
            t = np.clip(-(ax * dx + ay * dy) / np.where(length2 > 0, length2, 1.0), 0.0, 1.0)
            d = np.hypot(ax + t * dx, ay + t * dy)
            k = np.argmin(d, axis=1)
            rows = np.arange(len(k))
            out[i:i + chunk] = (self.before[k] + t[rows, k] * self.seg[k]) * geodesy.R_MEAN_M
        return out


def _ruler(path) -> PathRuler:
    return path if isinstance(path, PathRuler) else PathRuler(path)


def _along_m(path, lat: float, lon: float) -> float:
    """How far along the path, in metres on the mean sphere, its nearest point to (lat, lon) is. path is a list of
    (lat, lon) points or a PathRuler made from one."""
    return _closest_m(path, lat, lon)[1]


def _closest_m(path, lat: float, lon: float) -> tuple[float, float]:
    """How far (lat, lon) is from the path, and how far along the path its nearest point is,
    in metres on the mean sphere. Exact enough for the short distances it is used for. path is a list of (lat, lon)
    points or a PathRuler made from one, which a search measuring many points along one path makes once."""
    return _ruler(path).closest_m(lat, lon)


def most_specific_first(areas, tiers: list[str] = ()) -> list[Area]:
    """Areas in the order "where am I" says them (LOC-2): by rank, higher first; then by tier, lower first,
    so where two tiers share a rank, a county comes before a region, and a region before a constituent
    country (P3-T17); then the smallest. An area with no tier comes after those with one."""
    place = {t: n for n, t in enumerate(tiers)}

    def tier_key(a: Area) -> int:
        n = place.get(a.record.get("tier"))
        return 1 if n is None else -n   # the lowest tier first, then the higher, then no tier

    return sorted(areas, key=lambda a: (-a.rank, tier_key(a), a.area_km2, a.id))


def _intervals(west: float, east: float) -> list[tuple[float, float]]:
    """A span of longitude, possibly across the 180 degree line, as spans that do not."""
    if west <= east:
        return [(west, east)]
    return [(west, 180.0), (-180.0, east)]


def _meet(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out = []
    for w1, e1 in a:
        for w2, e2 in b:
            w, e = max(w1, w2), min(e1, e2)
            if w <= e:
                out.append((w, e))
    return out


def _ends_apart_m(p, q) -> np.ndarray:
    """Metres between points in longitude and latitude, near enough for a few hundred metres."""
    p, q = np.asarray(p, dtype=float), np.asarray(q, dtype=float)
    dx = (p[..., 0] - q[..., 0] + 180.0) % 360.0 - 180.0
    dx = dx * np.cos(np.radians((p[..., 1] + q[..., 1]) / 2.0)) * 111_320.0
    dy = (p[..., 1] - q[..., 1]) * M_PER_DEG_LAT_MIN
    return np.hypot(dx, dy)


def _close_ends(ends: np.ndarray, metres: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """The pairs of points (lon, lat) under `metres` apart, as (i, j, metres) with i < j, closest first. A tree of
    the points finds them, so thousands of ends cost little; points either side of the 180 degree line are found."""
    import shapely

    if len(ends) < 2:
        return np.zeros(0, np.intp), np.zeros(0, np.intp), np.zeros(0)
    widest = max(math.cos(math.radians(min(float(np.abs(ends[:, 1]).max()), 89.0))), 0.01)
    deg = metres / M_PER_DEG_LAT_MIN / widest   # at least `metres` in any direction
    tree = shapely.STRtree(shapely.points(ends))
    found = [tree.query(shapely.points(ends + (shift, 0.0)), predicate="dwithin", distance=deg)
             for shift in (0.0, 360.0, -360.0)]
    i, j = np.concatenate(found, axis=1).astype(np.intp)
    keep = i < j
    i, j = i[keep], j[keep]
    apart = _ends_apart_m(ends[i], ends[j])
    keep = apart < metres
    i, j, apart = i[keep], j[keep], apart[keep]
    order = np.lexsort((j, i, apart))
    return i[order], j[order], apart[order]


def join_parts(lines: list, metres: float = JOIN_M, may_join=None) -> list:
    """Parts of one shared border joined where their ends meet (P3-T32c): two areas' outlines can miss each other
    by a metre or so, which leaves the border in parts, and the ends where they meet are not ends. The closest
    pair of ends under `metres` apart is joined first, until none is left; then a line whose own two ends meet
    (under JOIN_M), and that is longer than the gap many times over, is closed into a ring. Lines in longitude and
    latitude. With may_join(p, q), two ends (lon, lat) are joined only if it says so (P4-T17h), the next closest
    pair tried in their place.

    Joining never moves an end, so the pairs are found once and taken closest first, each end used once and no
    line joined to itself (P4-T17j): Sudan and South Sudan's border, in 494 parts, took 8 seconds the old way."""
    import shapely

    rings = [g for g in lines if shapely.is_closed(g)]
    parts = [shapely.get_coordinates(g) for g in lines if not shapely.is_closed(g)]
    parts = [c for c in parts if len(c) >= 2]
    ends = np.array([[c[0], c[-1]] for c in parts]).reshape(-1, 2)   # end 2k is part k's start, 2k + 1 its end
    chain = list(range(len(parts)))   # which chain of joined parts each part is in

    def top(k: int) -> int:
        while chain[k] != k:
            chain[k] = chain[chain[k]]
            k = chain[k]
        return k

    partner = {}   # end: the end it is joined to
    for i, j, _m in zip(*_close_ends(ends, metres)):
        i, j = int(i), int(j)
        if i in partner or j in partner or top(i // 2) == top(j // 2):
            continue
        if may_join is not None and not may_join(ends[i], ends[j]):
            continue
        partner[i], partner[j] = j, i
        chain[top(i // 2)] = top(j // 2)
    out = list(rings)
    seen = set()
    for start in range(len(ends)):
        if start in partner or start // 2 in seen:
            continue   # each chain is walked from a free end
        coords, at = [], start
        while True:
            k = at // 2
            seen.add(k)
            c = parts[k] if at % 2 == 0 else parts[k][::-1]   # runs from the end it is entered by
            if coords and np.array_equal(coords[-1][-1], c[0]):
                c = c[1:]
            coords.append(c)
            leave = at ^ 1
            if leave not in partner:
                break
            at = partner[leave]
        c = np.concatenate(coords)
        length = float(_ends_apart_m(c[:-1], c[1:]).sum())
        close = min(metres, JOIN_M)
        if len(c) >= 3 and _ends_apart_m(c[0], c[-1]) < close and length > 10.0 * close:
            c = np.concatenate([c, c[:1]])
        out.append(shapely.LineString(c))
    return out


def _union(shapes: list):
    """The shapes joined into one; any that are not valid, as a pack tile's shape that touches itself can be, are
    made valid first (P4-T17j): Serbia's shapes left GEOS with a "side location conflict", and opening a neighbour
    in Serbia's Bordering failed."""
    import shapely

    try:
        return shapely.union_all(shapes)
    except shapely.errors.GEOSException:
        parts = shapely.get_parts(shapely.make_valid(np.asarray(shapes, dtype=object)))
        return shapely.union_all(parts[np.isin(shapely.get_type_id(parts), (3, 6))])   # the areas, not lines


def listed_as(area: Area) -> str:
    """The identifier a feature is listed by (P4-T17c): its own, or, for a part of a street whose parts are in two
    layers, such as Church Lane, a road with a path at its end, the identifier the build gave all its parts
    (part_of, written by the osm-streets stage). So Nearby, search and Passed over list the street once."""
    return area.record.get("part_of") or area.record["id"]


def _place_key(area: Area) -> tuple:
    rec = area.record
    return rec.get("layer"), rec.get("type"), (rec.get("names") or {}).get("en") or rec.get("name")


def same_place(a: Area, b: Area, metres: float = SAME_PLACE_M) -> bool:
    """Whether two features are one thing at one place (P4-T17c): of one layer, type and name, with their points
    within `metres`, such as a telephone OpenStreetMap has twice, 30 centimetres apart. They are listed once."""
    if _place_key(a) != _place_key(b):
        return False
    p, q = a.record.get("point"), b.record.get("point")
    return p is not None and q is not None and float(_ends_apart_m(p, q)) <= metres


class _Once:
    """Things found, each with an area, listed once (P4-T17c): one for each feature by listed_as, and one for
    features at one place (same_place). better(new, old) says whether a new one takes an old one's place."""

    def __init__(self, better):
        self.better = better
        self.items: list = []
        self._by_key: dict[str, int] = {}
        self._by_place: dict[tuple, list[int]] = {}

    def add(self, item) -> bool:
        """Adds item, or puts it in the place of the one it is the same as if better; True if it was kept."""
        key = listed_as(item.area)
        k = self._by_key.get(key)
        if k is None:
            k = next((j for j in self._by_place.get(_place_key(item.area), ())
                      if same_place(self.items[j].area, item.area)), None)
        if k is None:
            k = len(self.items)
            self.items.append(item)
            self._by_place.setdefault(_place_key(item.area), []).append(k)
        elif self.better(item, self.items[k]):
            self.items[k] = item
            mine = self._by_place.setdefault(_place_key(item.area), [])
            if k not in mine:
                mine.append(k)
        else:
            return False
        self._by_key[key] = k
        return True


def _first_by_id(found, last: bool = False) -> list:
    """Crossings or passings, one for each feature by its identifier, though two packs hold it (P4-T3a), or its
    parts are in two layers (listed_as, P4-T17c), and one for features at one place (same_place): the first along
    the path, or with last the last (where the path leaves an area)."""
    once = _Once(lambda new, old: new.along_m > old.along_m if last else new.along_m < old.along_m)
    for c in found:
        once.add(c)
    return once.items


# A box no taller than this, in degrees of latitude (about 5.5 km), is found by _PackIndex.rows_within's binary search;
# a taller one is looked at every time (P6-T21d).
BAND_TALL_DEG = 0.05
BAND_COUNT = int(180 / BAND_TALL_DEG)   # the bands from the South Pole to the North


class _PackIndex:
    """What the store keeps about one pack: its features' boxes, and which pack tiles exist."""

    def __init__(self, pack: Pack, problems):
        self.pack = pack
        self.problems = problems
        self._boxes = None
        self._sizes = None
        self._ids = None
        self._layer_by_id = None
        self._layer_by_number = None
        self._aliases: dict[str, str] | None = None
        self._table = None   # the pack's compact feature table, when it has one (P4-T3f)
        self._layer_codes = None
        self._band = None    # the boxes in order of their south edge, for rows_within (P6-T21d)
        self._points: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
        self._tile_index: dict[tuple[str, int], tuple[np.ndarray, np.ndarray]] = {}
        by_kind: dict[tuple[str, int], list[tuple[int, int]]] = {}
        for key in pack.keys():
            parts = key.split("/")
            if parts[0] in ("tile", "draw") and len(parts) == 4:
                by_kind.setdefault((parts[0], int(parts[1])), []).append((int(parts[2]), int(parts[3])))
        for k, xy in by_kind.items():
            arr = np.array(xy, dtype=np.intp).reshape(-1, 2)
            self._tile_index[k] = (arr[:, 0], arr[:, 1])
        levels = sorted(pack.drawing_levels.values(), key=lambda d: d.get("view_km", 0))
        self.finest_drawing = levels[0] if levels else None
        self._stored_sets: dict[tuple[str, int], set] = {}

    def stored(self, kind: str, level: int) -> set:
        """The (x, y) of the pack tiles ("tile") or drawing tiles ("draw") that exist at a level."""
        key = (kind, level)
        if key not in self._stored_sets:
            found = self._tile_index.get(key)
            self._stored_sets[key] = set() if found is None else set(zip(found[0].tolist(), found[1].tolist()))
        return self._stored_sets[key]

    @property
    def boxes(self):
        """Arrays of the features' numbers and boxes: west, south, east, north."""
        if self._boxes is None:
            self._read_table()
        return self._boxes

    def rows_within(self, lat: float, reach_deg: float) -> np.ndarray:
        """The rows of `boxes` whose latitudes come within reach_deg of lat, in order: the rows Store._rows_within
        gives, found without reading every box (P6-T21d). The boxes no taller than BAND_TALL_DEG, nearly all of a
        regional pack's, are kept in order of their south edge, so those in a band are one slice found by binary
        search; the few taller ones, long rivers, roads and areas, are looked at every time. With England's 6.3
        million features, the full look took 14 milliseconds, and At, On and Near look at every step. The order is
        made at the first call and kept, 4 bytes a feature."""
        _numbers, boxes = self.boxes
        if self._band is None:
            height = boxes[:, 3] - boxes[:, 1]
            short = np.flatnonzero(height <= BAND_TALL_DEG)
            # Each short box by the band of BAND_TALL_DEG its south edge is in, as a 16-bit number, which numpy's
            # stable sort orders in one pass (a radix sort): England's took about a twentieth of a second, where
            # sorting the latitudes themselves took two seconds at the first step.
            bands = np.clip((boxes[short, 1] + 90.0) // BAND_TALL_DEG, 0, BAND_COUNT).astype(np.int16)
            order = np.argsort(bands, kind="stable")
            starts = np.searchsorted(bands[order], np.arange(BAND_COUNT + 2, dtype=np.int16), side="left")
            self._band = (short[order].astype(np.int32), starts.astype(np.intp),
                          np.flatnonzero(~(height <= BAND_TALL_DEG)))
        order, starts, tall = self._band
        # A short box in the band can reach up from the band below, so that band is taken too; every row is then
        # tested on the exact boxes.
        first = int(np.clip((lat - reach_deg + 90.0) // BAND_TALL_DEG - 1, 0, BAND_COUNT))
        last = int(np.clip((lat + reach_deg + 90.0) // BAND_TALL_DEG, 0, BAND_COUNT))
        if starts[last + 1] - starts[first] > len(order) // 8:   # a wide band: the full look, already in order, is quicker
            return Store._rows_within_reach(boxes, lat, reach_deg)
        rows = np.concatenate([order[starts[first]:starts[last + 1]].astype(np.intp), tall.astype(np.intp)])
        keep = (boxes[rows, 1] <= lat + reach_deg) & (boxes[rows, 3] >= lat - reach_deg)
        return np.sort(rows[keep])

    @property
    def points(self):
        """Each feature's point (lon, lat) from the feature table, in the order of `boxes`; None for a pack whose
        table is damaged."""
        if self._boxes is None:
            self._read_table()
        return None if self._table is None else self._table.points

    @property
    def sizes(self):
        """In the order of `boxes`: each feature's width in kilometres (infinity where the
        record has none) and its layer id, for the visible rule (P2-T4a)."""
        if self._boxes is None:
            self._read_table()
        return self._sizes

    @property
    def ids(self):
        """In the order of `boxes`: each feature's identifier."""
        if self._boxes is None:
            self._read_table()
        return self._ids

    def layer_of_id(self, identifier: str) -> str | None:
        """A feature's layer by its identifier, from the feature table, so a list of identifiers can be narrowed
        to a layer without reading their records (P3-T10a); None if the pack does not hold it. With a compact
        feature table, a search of it (P4-T3f); otherwise from a dictionary of every identifier, made once."""
        if self._boxes is None:
            self._read_table()
        if self._table is not None:
            try:
                number = self.pack.feature_number(identifier)
            except DamagedRecord:
                return None
            return None if number is None else self._table.layer_of(number)
        if self._layer_by_id is None:
            self._layer_by_id = dict(zip(self.ids.tolist(), self.sizes[1].tolist()))
        return self._layer_by_id.get(identifier)

    def layer_codes(self) -> tuple[list[str], np.ndarray]:
        """Each feature's layer as a small number, in the order of `boxes`, and the layer ids in that order, the
        order first met (mapcore.layers.visible). Stored in a compact feature table; otherwise worked out once."""
        if self._layer_codes is None:
            if self._boxes is None:
                self._read_table()
            if self._table is not None:
                self._layer_codes = (list(self._table.layer_names), self._table.layer_codes)
            else:
                # A dictionary, not np.unique: sorting the text of every layer id took about 0.7 s.
                layer_of = self._sizes[1]
                seen: dict = {}
                inverse = np.fromiter((seen.setdefault(i, len(seen)) for i in layer_of), np.intp, len(layer_of))
                self._layer_codes = ([str(i) for i in seen], inverse)
        return self._layer_codes

    @property
    def aliases(self) -> dict:
        """Each alias in the pack's feature records, with the identifier it stands for (P4-T3b)."""
        if self._aliases is None:
            self._read_table()
        return self._aliases

    def layer_of_number(self, number: int) -> str:
        """A feature's layer by its number, from the feature table, with no record read (P4-T3a)."""
        if self._boxes is None:
            self._read_table()
        if self._table is not None:
            return self._table.layer_of(number) if 0 <= number < self._table.count else ""
        if self._layer_by_number is None:
            numbers, _boxes = self.boxes
            self._layer_by_number = dict(zip(numbers.tolist(), self.sizes[1].tolist()))
        return self._layer_by_number.get(number, "")

    def _read_table(self) -> None:
        found = self.pack.table()   # the compact feature table, read as a few records (P4-T3f)
        if self.pack.table_problem is not None and self.pack.table_problem.message not in self.problems:
            self.problems.append(self.pack.table_problem.message)
        if found is not None:
            self._table = found
            self._aliases = found.aliases
            self._ids = found.ids
            self._sizes = (found.widths, found.layer_column())
            self._boxes = (found.numbers, found.boxes)
            return
        # A pack with its table damaged: made from every feature record, which are not kept.
        # The records read are let go at once, so the garbage collector is paused meanwhile: with them no longer
        # kept out of its full collections (P3-T24a), those collections took the reading from 4 to 9 seconds.
        numbers, box, widths, layer_of, ids = [], [], [], [], []
        aliases: dict[str, str] = {}
        was_on = gc.isenabled()
        gc.disable()
        try:
            for g, start in enumerate(self.pack.group_starts):
                try:
                    group = self.pack.read_group(g)
                except DamagedRecord as exc:
                    self.problems.append(exc.message)
                    continue
                self._table_rows(start, group, numbers, box, widths, layer_of, ids, aliases)
        finally:
            if was_on:
                gc.enable()
        self._aliases = aliases
        self._ids = np.array(ids, dtype=object)
        self._sizes = (np.array(widths, dtype=np.float64), np.array(layer_of, dtype=object))
        self._boxes = (np.array(numbers, dtype=np.intp), np.array(box, dtype=np.float64).reshape(-1, 4))

    @staticmethod
    def _table_rows(start, group, numbers, box, widths, layer_of, ids, aliases) -> None:
        for i, record in enumerate(group):
            numbers.append(start + i)
            box.extend(record["bbox"])
            width = record.get("width_km")
            widths.append(math.inf if width is None else float(width))
            layer_of.append(record.get("layer", ""))
            ids.append(record.get("id"))
            for alias in record.get("aliases") or ():   # only a regional pack's matched features have them
                aliases.setdefault(alias, record.get("id"))

    def points_of(self, layer: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """The features of a layer that are one point: their numbers, latitudes and longitudes, worked out once
        from the feature table (P3-T28p)."""
        if layer not in self._points:
            numbers, boxes = self.boxes
            keep = (self.sizes[1] == layer) & (boxes[:, 0] == boxes[:, 2]) & (boxes[:, 1] == boxes[:, 3])
            self._points[layer] = (numbers[keep], boxes[keep, 1].copy(), boxes[keep, 0].copy())
        return self._points[layer]

    def tiles_in(self, kind: str, level: int, x0: int, x1: int, y0: int, y1: int):
        """The (x, y) of stored tiles at a level within the ranges, both ends included."""
        found = self._tile_index.get((kind, level))
        if found is None:
            return []
        xs, ys = found
        keep = (xs >= x0) & (xs <= x1) & (ys >= y0) & (ys <= y1)
        return list(zip(xs[keep].tolist(), ys[keep].tolist()))



def _sorted_has(numbers: np.ndarray, number: int) -> bool:
    """Whether a sorted array of feature numbers holds this one (Store.held_numbers)."""
    k = int(np.searchsorted(numbers, number))
    return k < len(numbers) and int(numbers[k]) == number

class Store:
    """Questions about the places in the installed packs.

    `packs` are Pack objects or paths. Questions may come from any thread.
    """

    def __init__(self, packs, cache_bytes: int | None = None):
        self.problems: list[str] = []
        self.cache = TileCache(cache_bytes) if cache_bytes else TileCache()
        self._indexes: list[_PackIndex] = []
        self._lock = threading.RLock()
        # The world tree (P3-T9a): each branch's members, and their records for their names.
        self._tree_children: dict[str, set] | None = None
        self._tree_rows: dict[str, dict] = {}
        # Which name is said and shown (P3-T12a), shared with every Area this store makes.
        self.naming = names_mod.Naming()
        # A tile's shapes are shared and prepared, and Shapely builds a prepared shape's index on
        # its first use, which is not safe from two threads at once: the Crossed and passed
        # search and a step's lookup together made Windows stop the program (P2-T17w). Every
        # use of a tile's shape is under this lock, one shape test at a time, so a step never
        # waits for a whole search.
        self._shapes = threading.Lock()
        self._parted: dict[str, bool] = {}   # barely_parted's answers, by island
        self._like_boxes: dict[tuple, tuple] = {}   # box_like's boxes of some layers, by pack and layers
        # water_islands' answers, by water: (the islands in it by their shore, how many of them the stored "held"
        # leaves out, and how many the stored "counts" leaves out) (P3-T32g)
        self._isles: dict[str, tuple[list[str], int, int]] = {}
        self._lengths: dict[str, float] = {}   # length_km, once measured (DP338)
        opened = [p if isinstance(p, Pack) else Pack(p)
                  for p in (packs if isinstance(packs, (list, tuple)) else [packs])]
        # The most detailed first (P4-T3a): regional packs, the finest coverage first, then the world pack.
        for k in detail_order(opened):
            self._indexes.append(_PackIndex(opened[k], self.problems))
        self._coverages = [coverage_of(i.pack) for i in self._indexes]
        world = [p for p, cov in enumerate(self._coverages) if cov is None]
        self._world = world[0] if world else None   # the world pack that answers where no regional pack does
        # Each layer's packs, so a feature of a layer only one pack holds is never looked for in another (P4-T3b).
        self._layer_packs: dict[str, list[int]] = {}
        for p, index in enumerate(self._indexes):
            for layer in (index.pack.manifest or {}).get("layers") or ():
                self._layer_packs.setdefault(layer, []).append(p)
        # A feature several packs hold: its merged record, by id; and the merged relationships given, by id.
        self._merged: dict[str, tuple] = {}
        self._merged_rel: dict[str, dict] = {}
        # A holder's shape where the features asked about are, for wholly_in_by_shape, the last few (P4-T17g).
        self._holder_land: dict[tuple, object] = {}
        self._shared_by_layer: dict[str, frozenset | None] = {}   # shared_ids, by layer (P4-T3h)
        self._intervals_by_layer: dict[tuple[int, str], bool] = {}   # layer_has_intervals (P4-T3h)
        # The packs' networks, read a network record at a time as network mode asks (P5-T2a).
        self.network = Networks(self)

    @property
    def packs(self) -> list[Pack]:
        return [i.pack for i in self._indexes]

    def close(self) -> None:
        for i in self._indexes:
            i.pack.close()

    def set_names(self, choice: str) -> None:
        """Which name is said and shown: "english" or "local" (P3-T12a). Every Area this store made follows it."""
        self.naming.choice = choice if choice in names_mod.CHOICES else names_mod.ENGLISH

    def _name(self, rec: dict) -> names_mod.Name:
        return self.naming.name_of(rec)

    def _note(self, exc: DamagedRecord) -> None:
        if exc.message not in self.problems:
            self.problems.append(exc.message)

    # Reading tiles -------------------------------------------------------------

    def _covering(self, lat: float, lon: float) -> list[int]:
        """The packs that answer at a point, most detailed first (P4-T3a): each regional pack whose coverage
        holds it, then the world pack. A second world pack is not asked, as before Phase 4."""
        out = [p for p, cov in enumerate(self._coverages) if cov is not None and cov.covers(lat, lon)]
        if self._world is not None:
            out.append(self._world)
        return out

    def _used(self, skip=frozenset()) -> list[int]:
        """Every pack a question over a path may ask: the regional packs and the world pack, less those in skip."""
        return [p for p, cov in enumerate(self._coverages) if (cov is not None or p == self._world) and p not in skip]

    def wide_skip(self, zoom_km: float | None) -> frozenset:
        """The regional packs left out at a zoom (P4-T3h): each whose draw_below_km the zoom is not narrower than,
        so the world pack alone answers there, as it alone draws the map (drawn_packs). Before, Nearby and Crossed
        and passed read England's pack tiles, every street in them, for layers not shown at that zoom: 350 seconds
        for Nearby at 1,000 km over the Yorkshire Dales. None, for no zoom, leaves none out."""
        if zoom_km is None:
            return frozenset()
        return frozenset(p for p, cov in enumerate(self._coverages)
                         if cov is not None and cov.draw_below_km > 0 and zoom_km >= cov.draw_below_km)

    def _hidden(self, p: int, layer: str, lat: float, lon: float, skip=frozenset()) -> bool:
        """Whether pack p's features of a layer are left out at a point, because a more detailed pack covers
        the point and answers for that layer there (P4-T3a). A pack in skip answers for nothing (P4-T3h)."""
        for q in range(p):
            cov = self._coverages[q]
            if cov is not None and q not in skip and layer in cov.layers and cov.covers(lat, lon):
                return True
        return False

    def _taken(self, packs) -> list[frozenset]:
        """For each of the packs, in order, the layers the packs before it answer for: those it leaves out."""
        out, taken = [], frozenset()
        for p in packs:
            out.append(taken)
            cov = self._coverages[p]
            if cov is not None:
                taken = taken | cov.layers
        return out

    def drawn_packs(self, zoom_km: float, boxes) -> list[int]:
        """The packs a view draws, most detailed first (P4-T3a): each regional pack whose coverage meets one of
        the view's boxes (west, south, east, north), when the view is narrower than the pack's draw_below_km,
        then the world pack. A wider view is drawn by the world pack alone."""
        out = []
        for p, cov in enumerate(self._coverages):
            if cov is not None and zoom_km < cov.draw_below_km and any(cov.meets_box(b) for b in boxes):
                out.append(p)
        if self._world is not None:
            out.append(self._world)
        return out

    def coverage(self, p: int):
        """Pack p's coverage (mapcore.store.packs_combined.Coverage), or None for the world pack."""
        return self._coverages[p]

    def _tile(self, p: int, kind: str, level: int, x: int, y: int) -> TileData:
        """The tile entries of a pack tile ("tile") or drawing tile ("draw"), cached."""
        index = self._indexes[p]

        def load() -> TileData:
            try:
                data = TileData(index.pack.compact_tile(kind, level, x, y))
                memory.settle()   # its entries stay while it is cached, out of full garbage collections (P3-T24a)
                return data
            except DamagedRecord as exc:
                self._note(exc)
                return TileData([])

        return self.cache.get((p, kind, level, x, y), load)

    def warm(self, lat: float, lon: float, around: int = 1) -> int:
        """Read the pack tiles round a point into the cache, at every tile
        level. Returns how many were read."""
        lon = geodesy.wrap_lon(lon)
        count = 0
        for p in self._covering(lat, lon):
            for level in self._indexes[p].pack.tile_levels:
                x, y = tiles.tile_of(lon, lat, level)
                n = 2 ** level
                for dx in range(-around, around + 1):
                    for dy in range(-around, around + 1):
                        tx, ty = (x + dx) % n, y + dy
                        if 0 <= ty < n and (tx, ty) in self._indexes[p].stored("tile", level):
                            self._tile(p, "tile", level, tx, ty)
                            count += 1
        return count

    def prefetch(self, lat: float, lon: float):
        """Warm the cache round a point in the background, where threads exist
        (not in the browser, where the caller warms it between steps).
        Returns the thread, or None."""
        try:
            thread = threading.Thread(target=self.warm, args=(lat, lon), daemon=True)
            thread.start()
            return thread
        except (RuntimeError, OSError):
            return None

    # Feature records -------------------------------------------------------------

    def _holding(self, identifier: str, layer: str | None = None) -> list[tuple[int, int]]:
        """Every pack holding a feature, most detailed first, as (pack, feature number). With its layer known,
        only the packs that have that layer are asked."""
        out = []
        packs = self._layer_packs.get(layer, ()) if layer is not None else range(len(self._indexes))
        for p in packs:
            try:
                number = self._indexes[p].pack.feature_number(identifier)
            except DamagedRecord as exc:
                self._note(exc)
                continue
            if number is not None:
                out.append((p, number))
        return out

    def _merge(self, identifier: str, layer: str | None = None):
        """A feature from every pack holding it (P4-T3b), as (pack, number, record, others), or None. The first
        is the most detailed pack's whole record (not partial), else the world pack's, else the most detailed
        pack's; `record` is it merged with the others (packs_combined.merge_records); `others` are the other
        packs' records, as (pack, record), empty when one pack holds it."""
        got = self._merged.get(identifier)
        if got is not None:
            return got
        records = []
        for p, number in self._holding(identifier, layer):
            try:
                records.append((p, number, self._indexes[p].pack.feature(number)))
            except DamagedRecord as exc:
                self._note(exc)
        if not records:
            return None
        whole = [r for r in records if not r[2].get("partial")]
        world = [r for r in records if r[0] == self._world]
        first = (whole or world or records)[0]
        others = [(p, rec) for p, _n, rec in records if p != first[0]]
        record = merge_records(first[2], [rec for _p, rec in others]) if others else first[2]
        got = (first[0], first[1], record, others)
        if others:
            self._merged[identifier] = got   # few: the features both packs hold
        return got

    def _alias(self, identifier: str) -> str | None:
        """The identifier an alias stands for, or None (P4-T3b)."""
        for p, index in enumerate(self._indexes):
            if self._coverages[p] is None:
                continue   # a world pack's features have no aliases
            real = index.aliases.get(identifier)
            if real is not None:
                return real
        return None

    def _merge_or_alias(self, identifier: str):
        got = self._merge(identifier)
        if got is None:
            real = self._alias(identifier)
            if real is not None:
                got = self._merge(real)
                return (real, got) if got is not None else (identifier, None)
        return identifier, got

    def feature(self, identifier: str) -> Area | None:
        """The area with this identifier, or None: one feature, merged from every pack holding it (P4-T3b). An
        alias, a regional feature's own identifier before matching, finds it too."""
        _identifier, got = self._merge_or_alias(identifier)
        if got is None:
            return None
        p, number, record, _others = got
        return Area(p, number, record, self.naming)

    def layer_of(self, identifier: str) -> str | None:
        """A feature's layer, from the feature table held in memory, with no record read; None if not found."""
        for index in self._indexes:
            found = index.layer_of_id(identifier)
            if found is not None:
                return found
        return None

    def relationships(self, identifier: str) -> dict:
        """A feature's stored relationships (P3-T3e, architecture 6.5): in, same, overlaps, partly, next, near,
        crosses, crossed_by, along, water_in and counts, by the other features' identifiers.
        docs/developer/pack-format.md, relations/G, says what each holds. Empty for a feature with none, one not
        found.

        A feature several packs hold has their relationships merged (P4-T3b, packs_combined.merge_relationships):
        the whole record's pack answers for the layers it is the authority on, and the others add what concerns
        other layers. A regional pack's feature is put inside the world's holders of the top of its "in": a parish
        is in its district, its county and its country, then in whatever holds the country in the world pack."""
        got = self._merged_rel.get(identifier)
        if got is not None:
            return got
        asked = identifier
        identifier, merged = self._merge_or_alias(identifier)
        if merged is None:
            return {}
        p, _number, record, others = merged
        try:
            rel = self._indexes[p].pack.relationships(identifier)
        except DamagedRecord as exc:
            self._note(exc)
            return {}
        cov = self._coverages[p]
        if not others and cov is None:
            return rel   # a feature of the world pack alone, as before Phase 4
        if others:
            authority = self._authority(p, record)
            rest = []
            for q, rec in others:
                try:
                    rest.append((self._indexes[q].pack.relationships(identifier), bool(rec.get("partial"))))
                except DamagedRecord as exc:
                    self._note(exc)
            rel = merge_relationships(rel, rest, authority, self.layer_of)
        if cov is not None:
            rel = self._held_above(identifier, rel)
        with self._lock:
            if len(self._merged_rel) >= MERGED_KEPT:
                self._merged_rel.pop(next(iter(self._merged_rel)))   # the oldest
            self._merged_rel[asked] = rel
        return rel

    def _authority(self, p: int, record: dict) -> frozenset:
        """The layers pack p answers for alone about its feature (P4-T3b): a regional pack holding all of it, its
        coverage's layers; the world pack, or a pack holding only part of it, every layer it has."""
        cov = self._coverages[p]
        if cov is not None and not record.get("partial"):
            return cov.layers
        return frozenset((self._indexes[p].pack.manifest or {}).get("layers") or ())

    def _held_above(self, identifier: str, rel: dict) -> dict:
        """A regional pack's feature's relationships with "in" carried on above the pack's own areas (P4-T3b): the
        merged "in" of the top of its own "in", such as the world's holders of the United Kingdom, added after
        it. The top's own "in" is carried on in the same way, so this reaches the top of the world's."""
        held = rel.get("in")
        if not held or held[-1] == identifier:
            return rel
        above = self.relationships(held[-1]).get("in", ())
        mentioned = {i if isinstance(i, str) else i[0] for k in ("in", "same", "overlaps", "partly")
                     for i in rel.get(k, ())}
        more = [i for i in above if i not in mentioned and i != identifier]
        if not more:
            return rel
        rel = dict(rel)
        rel["in"] = [*held, *more]
        return rel

    def _area(self, p: int, number: int, merged: bool = True) -> Area | None:
        """Pack p's feature: one feature, its records merged when other packs hold it too (P4-T3b), so its pack
        and number may be another pack's. With merged False, pack p's own, to measure on pack p's shapes."""
        try:
            record = self._indexes[p].pack.feature(number)
        except DamagedRecord as exc:
            self._note(exc)
            return None
        if merged and len(self._layer_packs.get(record.get("layer"), ())) > 1:   # another pack has its layer
            got = self._merge(record["id"], record.get("layer"))
            if got is not None and got[3]:
                return Area(got[0], got[1], got[2], self.naming)
        return Area(p, number, record, self.naming)

    def table_facts(self, p: int, number: int) -> tuple[str, str, float | None] | None:
        """Pack p's feature's identifier, layer and width in km (None where its record has none), from the pack's
        compact feature table, with no feature record read (P4-T3g), as _area would give them; None when the pack
        has no table, or another pack holds the feature too, so _area merges its record with another's.
        Feature records are in groups by identifier, not by place, so each feature a drawing needs read a whole
        group: about 2 ms each in the browser, a minute for England's first drawing. A layer both packs have,
        such as rivers or counties, once read every record: 26 of a drawing's 33 seconds at 100 km over the
        Yorkshire Dales (P4-T3h); now only the features both packs hold are read (shared_ids)."""
        index = self._indexes[p]
        if index._boxes is None:
            index._read_table()
        found = index._table
        if found is None or not 0 <= number < found.count:
            return None
        layer = found.layer_of(number)
        if not layer:
            return None
        ident = found.ids.one(number)
        if len(self._layer_packs.get(layer, ())) > 1:
            shared = self.shared_ids(layer)
            if shared is None or ident in shared:
                return None
        width = float(found.widths[number])
        return ident, layer, (None if width == math.inf else width)

    def layer_has_intervals(self, p: int, layer: str) -> bool:
        """Whether pack p's records of a layer name the intervals they belong to (DAT-13), such as the lines of
        latitude and longitude, which mark every line. Found once for each layer from its first, middle and last
        records, so the drawing's interval test reads no other record (P4-T3h): it read 36,000 records, 10 of a
        drawing's 20 seconds at 50 km over Winchester. True when the pack has no table, so the record decides."""
        key = (p, layer)
        got = self._intervals_by_layer.get(key)
        if got is not None:
            return got
        index = self._indexes[p]
        if index._boxes is None:
            index._read_table()
        table = index._table
        got = True
        if table is not None:
            names = list(table.layer_names)
            rows = np.flatnonzero(table.layer_codes == names.index(layer)) if layer in names else np.zeros(0, np.intp)
            sample = sorted({int(rows[0]), int(rows[len(rows) // 2]), int(rows[-1])}) if len(rows) else []
            try:
                got = any("intervals" in index.pack.feature(n) for n in sample)
            except DamagedRecord as exc:
                self._note(exc)
                got = True
        self._intervals_by_layer[key] = got
        return got

    def shared_ids(self, layer: str) -> frozenset | None:
        """The identifiers of a layer's features that more than one pack holds, the ones _area merges (P4-T3b),
        worked out once for each layer from the compact feature tables; None when a pack with the layer has no
        table. England's and the world's rivers, lakes and counties are mostly in one pack only (P4-T3h)."""
        cache = self._shared_by_layer
        if layer in cache:
            return cache[layer]
        seen: set = set()
        shared: set = set()
        result: frozenset | None
        for q in self._layer_packs.get(layer, ()):
            index = self._indexes[q]
            if index._boxes is None:
                index._read_table()
            table = index._table
            if table is None:
                result = None
                break
            names = list(table.layer_names)
            if layer not in names:
                continue
            rows = np.flatnonzero(table.layer_codes == names.index(layer)).tolist()
            ids = {table.ids.one(n) for n in rows}
            shared |= seen & ids
            seen |= ids
        else:
            result = frozenset(shared)
        cache[layer] = result
        return result

    # What is at a point ------------------------------------------------------------

    def at(self, lat: float, lon: float, layers=None) -> list[Area]:
        """Every area at the point, most specific first (LOC-2): by rank, higher
        first, then smallest area. `layers` limits the answer to some layer ids."""
        import shapely

        lon = geodesy.wrap_lon(lon)
        found: dict[tuple[int, int], Area] = {}
        seen: set = set()
        covering = self._covering(lat, lon)
        for p, taken in zip(covering, self._taken(covering)):
            index = self._indexes[p]
            for level in index.pack.tile_levels:
                x, y = tiles.tile_of(lon, lat, level)
                if (x, y) not in self._indexes[p].stored("tile", level):
                    continue
                data = self._tile(p, "tile", level, x, y)
                for i, entry in enumerate(data.entries.heads()):
                    if (p, entry.feature) in found or entry.kind not in tiles.AREA_KINDS:
                        continue   # lines and points have no inside, so are never "here"
                    if taken and index.layer_of_number(entry.feature) in taken:
                        continue   # a more detailed pack answers for this layer here (P4-T3a)
                    if entry.kind != tiles.COVERED:
                        with self._shapes:
                            inside = shapely.intersects_xy(data.shape(i), lon, lat)
                        if not inside:
                            continue
                    area = self._area(p, entry.feature)
                    if area is not None and (layers is None or area.layer in layers) and area.id not in seen:
                        found[(p, entry.feature)] = area
                        seen.add(area.id)
        return most_specific_first(found.values(), self.tiers)

    @property
    def tiers(self) -> list[str]:
        """The tiers, highest first, from the first pack that lists them (P3-T17): a pack written before
        tiers lists none."""
        for index in self._indexes:
            found = (index.pack.manifest or {}).get("tiers")
            if found:
                return list(found)
        return []

    # Lines along a path (P2-T10a) ---------------------------------------------------

    def crossed_lines(self, path, layers=None, accept=None, zoom_km: float | None = None) -> list[Crossing]:
        """The line features a move's path crosses: crossed_lines_steps, run to its end."""
        return _run_steps(self.crossed_lines_steps(path, layers=layers, accept=accept, zoom_km=zoom_km))

    def crossed_lines_steps(self, path, layers=None, accept=None, zoom_km: float | None = None):
        """The line features a move's path crosses, in the order it crosses them, each
        once, where it is first crossed (ANN-2, for Crossed and passed). `path` is the
        move's (lat, lon) points (geodesy.Move.path). `layers` limits the answer to
        some layer ids. Only layers whose definition says geometry: line are looked
        at, so a pack with none reads nothing. `accept`, when given, is a function of an
        area that says whether to count it. `zoom_km` leaves out the packs wide_skip names (P4-T3h).

        A generator: it yields between pack tiles, and every STEP_ENTRIES features within one, so the web can do it
        in parts (P4-T17bf); its return value is the list."""
        import shapely

        pieces = [shapely.LineString(c) for c in path_pieces(path)]
        ruler = PathRuler(path) if pieces else None   # measured along many times, made once (P5-T13q)
        if not pieces:
            return []
        # Each crossing point, measured along the path all together at the end (P5-T13q).
        met_at: list[tuple[tuple[int, int], Area, float, float]] = []
        skip = self.wide_skip(zoom_km)
        for p in self._used(skip):
            index = self._indexes[p]
            line_layers = {d["id"] for d in index.pack.layers or [] if d.get("geometry") == "line"}
            if layers is not None:
                line_layers &= set(layers)
            if not line_layers:
                continue
            for piece in pieces:
                west, south, east, north = piece.bounds
                shapely.prepare(piece)
                for level in index.pack.tile_levels:
                    x0, y0 = tiles.tile_of(west, south, level)
                    x1, y1 = tiles.tile_of(east, north, level)
                    for x, y in index.tiles_in("tile", level, x0, x1, y0, y1):
                        if not piece.intersects(shapely.box(*tiles.tile_box(level, x, y))):
                            continue
                        yield
                        data = self._tile(p, "tile", level, x, y)
                        for i, entry in enumerate(data.entries.heads()):
                            if i and not i % STEP_ENTRIES:
                                yield
                            # The layer first, from the feature table, so no street's shape is decoded only to
                            # be left out (P4-T3h).
                            if entry.kind != tiles.LINES or not self._layer_maybe(index, entry.feature, line_layers):
                                continue
                            with self._shapes:
                                met = shapely.intersection(data.shape(i), piece)
                            if met.is_empty:
                                continue
                            area = self._area(p, entry.feature)
                            if area is None or area.layer not in line_layers or (
                                    accept is not None and not accept(area)):
                                continue
                            for point in shapely.get_coordinates(met).tolist():
                                if self._hidden(p, area.layer, point[1], point[0], skip):
                                    continue   # a more detailed pack answers for this layer here (P4-T3a)
                                met_at.append(((p, entry.feature), area, point[1], point[0]))
        found: dict[tuple[int, int], Crossing] = {}
        if met_at:
            alongs = ruler.along_many([m[2] for m in met_at], [m[3] for m in met_at]).tolist()
            for (key, area, lat, lon), along in zip(met_at, alongs):
                old = found.get(key)
                if old is None or along < old.along_m:
                    found[key] = Crossing(area, lat, lon, along)
        return sorted(_first_by_id(found.values()), key=lambda c: (c.along_m, c.area.id))

    def along_path(self, path, passed_m: float, layers=None, accept=None, cancelled=None,
                   zoom_km: float | None = None) -> list[Passed]:
        """along_path_steps, run to its end. `cancelled`, when given, is asked at each step, and when it says yes
        the search stops with Cancelled."""
        return _run_steps(self.along_path_steps(path, passed_m, layers=layers, accept=accept, zoom_km=zoom_km),
                          cancelled)

    def along_path_steps(self, path, passed_m: float, layers=None, accept=None, zoom_km: float | None = None):
        """Crossed and passed (P2-T5, ANN-2, architecture 7.5): what a move's path went over
        or near, in the order along the path. Lines it crosses; areas it enters and leaves
        with neither its start nor its end in them; points within passed_m of it. `layers`
        and `accept` limit the answer as in nearby(); the view does not, because a long step
        can reach beyond it. `zoom_km` leaves out the packs wide_skip names (P4-T3h).

        A generator, which yields between pack tiles and every STEP_ENTRIES features within one, and returns the
        list: the desktop runs it on a thread of its own, asking between steps whether to stop; the web runs a few
        steps at a time when its worker is idle, so a key pressed during it is answered at once (P4-T17bf, DP233).

        It works across the 180 degree line and over the poles, through path_pieces()."""
        import shapely

        path = [tuple(p) for p in path]
        pieces = [shapely.LineString(c) for c in path_pieces(path)]
        ruler = PathRuler(path) if pieces else None   # P5-T13q
        if not pieces:
            return []
        lines = yield from self.crossed_lines_steps(path, layers=layers, accept=accept, zoom_km=zoom_km)
        out: list[Passed] = [Passed(c.area, "crossed", c.lat, c.lon, 0.0, c.along_m) for c in lines]
        yield
        start, end = path[0], path[-1]
        skip = self.wide_skip(zoom_km)
        ends = set()
        for a in self.at(*start) + self.at(*end):
            # The same feature in every pack that holds it, so a feature you start or end in is never "passed
            # over" because another pack holds it too (P4-T3a).
            for q in self._used(skip):
                number = a.number if q == a.pack else self._indexes[q].pack.feature_number(a.id)
                if number is not None:
                    ends.add((q, number))
        over: dict[tuple[int, int], Passed] = {}
        near: dict[tuple[int, int], Passed] = {}
        dlat = passed_m / M_PER_DEG_LAT_MIN
        for p in self._used(skip):
            index = self._indexes[p]
            kinds = {d["id"]: d.get("geometry", "area") for d in index.pack.layers or []}
            wanted = {k for k, g in kinds.items() if g in ("area", "point") and (layers is None or k in layers)}
            if not wanted:
                continue
            for piece in pieces:
                shapely.prepare(piece)
                west, south, east, north = piece.bounds
                worst = math.cos(math.radians(min(89.0, max(abs(south), abs(north)) + dlat)))
                dlon = passed_m / (111_320.0 * worst)
                reach = (max(-180.0, west - dlon), max(-90.0, south - dlat),
                         min(180.0, east + dlon), min(90.0, north + dlat))
                wide = shapely.buffer(piece, max(dlat, dlon)) if passed_m > 0 else piece
                for level in index.pack.tile_levels:
                    x0, y0 = tiles.tile_of(reach[0], reach[1], level)
                    x1, y1 = tiles.tile_of(reach[2], reach[3], level)
                    for x, y in index.tiles_in("tile", level, x0, x1, y0, y1):
                        box = shapely.box(*tiles.tile_box(level, x, y))
                        if not wide.intersects(box):
                            continue
                        yield
                        data = self._tile(p, "tile", level, x, y)
                        for i, entry in enumerate(data.entries.heads()):
                            if i and not i % STEP_ENTRIES:
                                yield
                            # The layer first, from the feature table, so no shape of a layer not asked for is
                            # decoded (P4-T3h).
                            if entry.kind == tiles.LINES or not self._layer_maybe(index, entry.feature, wanted):
                                continue
                            key = (p, entry.feature)
                            if entry.kind == tiles.POINTS:
                                self._passed_point(data, i, key, ruler, passed_m, wanted, accept, near, skip)
                            elif key not in ends:
                                self._passed_over(data, i, box, key, piece, ruler, wanted, accept, over, skip)
        out += _first_by_id(over.values(), last=True)
        out += _first_by_id(near.values())
        return sorted(out, key=lambda c: (c.along_m, c.area.id))

    def entries_of_layers(self, p: int, data: TileData, layers) -> list[int] | None:
        """The indexes of a tile's entries whose features are in the layers, from pack p's compact feature table
        with no record read (P4-T3h); None when they all are, or the pack has no table. The drawing decodes only
        these: at 25 km a tile of England's pack holds every street and footpath, though none is drawn there,
        and decoding them all took 20 seconds of the drawing."""
        index = self._indexes[p]
        if index._boxes is None:
            index._read_table()
        table = index._table
        if table is None or not data.entries:
            return None
        numbers = data.numbers
        if int(numbers.max()) >= table.count:
            return None
        names = table.layer_names
        wanted = np.array([k for k, name in enumerate(names) if name in layers], dtype=np.intp)
        keep = np.isin(table.layer_codes[numbers], wanted)
        if keep.all():
            return None
        return np.flatnonzero(keep).tolist()

    @staticmethod
    def _layer_maybe(index, number: int, layers) -> bool:
        """Whether a feature may be in one of the layers, from the compact feature table with no record read
        (P4-T3h); True when the pack has no table, so the record decides as before."""
        if index._boxes is None:
            index._read_table()
        if index._table is None:
            return True
        return index.layer_of_number(number) in layers

    def _passed_point(self, data, i, key, path, passed_m, wanted, accept, near, skip=frozenset()) -> None:
        import shapely

        old = near.get(key)
        with self._shapes:
            points = shapely.get_coordinates(data.shape(i)).tolist()
        for lon, lat in points:
            closest, along = _closest_m(path, lat, lon)
            if closest > passed_m or (old is not None and old.closest_m <= closest):
                continue
            area = self._area(*key)
            if area is None or area.layer not in wanted or (accept is not None and not accept(area)):
                return
            if self._hidden(key[0], area.layer, lat, lon, skip):
                continue   # a more detailed pack answers for this layer here (P4-T3a)
            old = near[key] = Passed(area, "passed", lat, lon, closest, along)

    def _passed_over(self, data, i, box, key, piece, path, wanted, accept, over, skip=frozenset()) -> None:
        import shapely

        with self._shapes:
            shape = box if data.entries.kinds[i] == tiles.COVERED else data.shape(i)
            met = shapely.intersection(shape, piece)
        if met.is_empty:
            return
        area = self._area(*key)
        if area is None or area.layer not in wanted or (accept is not None and not accept(area)):
            return
        # Where the path leaves it, the last point inside along the path.
        old = over.get(key)
        for lon, lat in shapely.get_coordinates(met).tolist():
            if self._hidden(key[0], area.layer, lat, lon, skip):
                continue   # a more detailed pack answers for this layer here (P4-T3a)
            along = _along_m(path, lat, lon)
            if old is None or along > old.along_m:
                old = over[key] = Passed(area, "passed over", lat, lon, 0.0, along)

    # Nearby ------------------------------------------------------------------------

    def nearby(self, lat: float, lon: float, radius_m: float, limit: int = 20,
               layers=None, exclude=(), accept=None, zoom_km: float | None = None, window=None,
               shown_m: float | None = None) -> list[Near]:
        """The areas within radius_m of the point, nearest first, at most `limit`. With `window` (render.window.Window),
        only those with some part in the map window (in_window, P4-T17az); radius_m is then its reach_m.

        Each has its nearest point, found in a flat view round the location
        and then measured on the ellipsoid (INF-3, INF-7). Areas the point is
        inside come first with distance 0; callers that want only the
        surroundings leave them out. `exclude` is a collection of identifiers.
        `accept`, when given, is a function of an area that says whether to count it
        (the visible rule's size test, NAV-13). `zoom_km`, when given, leaves out a regional pack the map is
        not drawn from at that zoom (wide_skip, P4-T3h). Each thing is listed once (P4-T17c): a street whose parts
        are in two layers (listed_as), and two features of one name and kind at one place (same_place), at the
        nearer. `shown_m`, when given, the zoom in metres, leaves out at once, from the feature table, a feature whose
        shown from scale is closer (P4-T17bh): Somerset's thousands of hamlets at 25 km are not read to be refused.
        """
        lon = geodesy.wrap_lon(lon)
        flat = Flat(lat, lon)
        # Every pack the radius may reach (P4-T3a). A pack's feature of a layer a more detailed pack answers
        # for is left out when its nearest point is in that pack's coverage; one both packs hold is given once,
        # at the nearer of its two nearest points, the more detailed pack's on a tie.
        # A feature is listed once, as are its parts in two layers and two features of one name and kind at one place
        # (_Once, P4-T17c): the nearest of them.
        def nearer(new, old):
            return (new.distance_m, new.area.id) < (old.distance_m, old.area.id)

        def by_distance(n):
            return n.distance_m, n.area.id

        best = _Once(nearer)
        skip = self.wide_skip(zoom_km)
        packs = self._used(skip) if any(c is not None for c in self._coverages) else self._covering(lat, lon)[:1]
        for p in packs:
            mine = _Once(nearer)
            results: list[Near] = []
            index = self._indexes[p]
            numbers, boxes = index.boxes
            rows = index.rows_within(lat, self._lat_reach_deg(radius_m))
            if layers is not None and len(rows):
                rows = self._rows_of_layers(index, numbers, rows, layers)
            if shown_m is not None and len(rows):
                rows = self._rows_shown(index, numbers, rows, shown_m)
            if window is not None and len(rows):
                rows = rows[_boxes_in_reach(boxes[rows], window.boxes)]
            bound = self._box_distance_m(boxes[rows], lat, lon)
            # Only boxes within reach are sorted (P4-T16d): the latitude band alone held most of England's
            # features at 25 km, and sorting them all was a fifth of the panel's time. The loop stops at the
            # first box beyond radius_m anyway, so what is found is the same.
            within = bound <= radius_m
            rows, bound = rows[within], bound[within]
            order = np.argsort(bound, kind="stable")
            for k, near_m in zip(rows[order].tolist(), bound[order].tolist()):
                if near_m > radius_m:
                    break
                if len(results) >= limit and results[limit - 1].distance_m <= near_m:
                    break
                if layers is not None and not self._layer_maybe(index, int(numbers[k]), layers):
                    continue   # the layer first, from the table, with no record read (P4-T3h)
                area = self._area(p, int(numbers[k]), merged=False)   # measured on pack p's own shapes
                if area is None or area.id in exclude or (layers is not None and area.layer not in layers) \
                        or (accept is not None and not accept(area)):
                    continue
                found = self._nearest(p, area, flat, lat, lon, near_m, radius_m, coarse=zoom_km is not None)
                if found is not None and not self._hidden(p, area.layer, found.lat, found.lon, skip) \
                        and (window is None or self.in_window(found, window)):
                    whole = self._area(p, int(numbers[k]))   # given as one feature (P4-T3b)
                    if mine.add(replace(found, area=whole) if whole is not None else found):
                        results = sorted(mine.items, key=by_distance)
            for found in results[:limit]:
                best.add(found)
        return sorted(best.items, key=by_distance)[:limit]

    @staticmethod
    def _rows_of_layers(index, numbers: np.ndarray, rows: np.ndarray, layers) -> np.ndarray:
        """The rows whose features are in the layers, from the compact feature table, all at once, before they are
        measured and sorted (P4-T17az): the map window's corner reaches farther than the scale distance, and at
        25 kilometres England's streets in reach, none of them shown, took most of Nearby's time. Unchanged when
        the pack has no table: _layer_maybe then lets each through, and its record decides."""
        if index._boxes is None:
            index._read_table()
        table = index._table
        if table is None:
            return rows
        wanted = np.array([k for k, name in enumerate(table.layer_names) if name in layers], dtype=np.intp)
        found = numbers[rows]
        inside = (found >= 0) & (found < table.count)
        keep = ~inside
        keep[inside] = np.isin(table.layer_codes[found[inside]], wanted)
        return rows[keep]

    @staticmethod
    def _rows_shown(index, numbers: np.ndarray, rows: np.ndarray, zoom_m: float) -> np.ndarray:
        """The rows whose shown from scale holds the zoom, from the compact feature table (P4-T17bh); unchanged when
        the pack has none, and then each record decides (VisibleRule.big_enough)."""
        from mapcore.layers.visible import SHOWN_SLACK_M

        shown_from = getattr(index._table, "shown_from", None)
        if shown_from is None:
            return rows
        found = numbers[rows]
        inside = (found >= 0) & (found < len(shown_from))
        keep = ~inside
        keep[inside] = shown_from[found[inside]] * 1000.0 >= zoom_m - SHOWN_SLACK_M
        return rows[keep]

    def points_near(self, lat: float, lon: float, radius_m: float, layer: str) -> list[Near]:
        """The places of one point in a layer within radius_m of the point, nearest first, measured on the
        ellipsoid, as Nearby measures a place (P3-T28p, for the town Where am I names). Only the points of
        that layer are looked at, from arrays kept in memory, so it is quick enough for every press of Space."""
        lon = geodesy.wrap_lon(lon)
        out: list[Near] = []
        seen: set = set()
        packs = self._used() if any(c is not None for c in self._coverages) else self._covering(lat, lon)[:1]
        for p in packs:
            numbers, lats, lons = self._indexes[p].points_of(layer)
            if not len(numbers):
                continue
            dlat = radius_m / M_PER_DEG_LAT_MIN
            keep = np.abs(lats - lat) <= dlat
            worst = math.cos(math.radians(min(89.9, abs(lat) + dlat)))
            dlon = math.degrees(radius_m / (geodesy.A_M * worst)) if worst > 1e-6 else 360.0
            if dlon < 180.0:
                keep &= np.abs((lons - lon + 180.0) % 360.0 - 180.0) <= dlon
            rows = np.nonzero(keep)[0]
            if not len(rows):
                continue
            dist, bear = geodesy.inverse_many(lat, lon, lats[rows], lons[rows])
            for k, d, b in zip(rows.tolist(), dist.tolist(), bear.tolist()):
                if d > radius_m or self._hidden(p, layer, float(lats[k]), float(lons[k])):
                    continue
                area = self._area(p, int(numbers[k]))
                if area is not None and area.id not in seen:
                    seen.add(area.id)
                    out.append(Near(area, d, 0.0 if d == 0.0 else b, float(lats[k]), float(lons[k]), d == 0.0))
        out.sort(key=lambda n: (n.distance_m, n.area.id))
        return out

    def points_by_box(self, south: float, west: float, north: float, east: float, layer: str) -> list[tuple]:
        """The places of one point in a layer inside a box, each once, as (area, latitude, longitude), from the
        arrays points_near uses, so it is quick enough for every move in network mode (P5-T13t: the points beside a
        road). A box that crosses the 180 degree line has west greater than east."""
        out: list[tuple] = []
        seen: set = set()
        mid_lat, mid_lon = (south + north) / 2.0, geodesy.wrap_lon((west + east) / 2.0 + (180.0 if west > east else 0.0))
        packs = self._used() if any(c is not None for c in self._coverages) else self._covering(mid_lat, mid_lon)[:1]
        for p in packs:
            numbers, lats, lons = self._indexes[p].points_of(layer)
            if not len(numbers):
                continue
            keep = (lats >= south) & (lats <= north)
            keep &= ((lons >= west) | (lons <= east)) if west > east else ((lons >= west) & (lons <= east))
            for k in np.nonzero(keep)[0].tolist():
                lat, lon = float(lats[k]), float(lons[k])
                if self._hidden(p, layer, lat, lon):
                    continue
                area = self._area(p, int(numbers[k]))
                if area is not None and area.id not in seen:
                    seen.add(area.id)
                    out.append((area, lat, lon))
        return out

    # Search (P3-T8b, SRB-1, SRB-2, architecture 7.9) ------------------------------------------------------

    def search(self, text: str, limit: int = 20, layers=None, near: tuple[float, float, float] | None = None,
               inside: str | None = None, here: tuple[float, float] | None = None) -> list[Found]:
        """Features whose names match what was typed, best first: by how well they match, then by importance
        and, given `here` (lat, lon), nearness to it (mapcore.search, P3-T32f). Only the search records of the
        words typed are read, never the whole index.

        Narrowing (SRB-2): `layers`, a collection of layer ids; `near`, (lat, lon, metres), the feature's point
        within that distance; `inside`, an identifier: the feature itself, or one the stored relationships put
        inside it, fully or partly, or crossing it. A pack with no search index finds nothing.
        One feature found by two of its names is listed once, by the better. A feature several packs hold is
        listed once too (P4-T3c, _one_result)."""
        query = search.Query(text)
        if not query.key:
            return []
        wanted = None if layers is None else set(layers)
        best: dict[str, tuple[tuple, Found]] = {}
        with self._lock:
            for p, index in enumerate(self._indexes):
                pack = index.pack
                if not pack.has_search:
                    continue
                for row in self._search_candidates(pack, query):
                    key = row[search.KEY]
                    if wanted is not None and row[search.LAYER] not in wanted:
                        continue
                    if row[search.ID].startswith(UNPARISHED_PREFIX):
                        continue   # land in no parish is never searched for (P5-T8a, DP243)
                    name, text = row[search.NAME], row[search.DESCRIPTION]
                    if row[search.LAYER] == "continents":
                        text = name   # format 6 stores countries partly in it after its name (P6-T106)
                    got = query.match(key, text[len(name):] if text.startswith(name) else text,
                                      row[search.LAYER])
                    if got is None:
                        continue
                    if near is not None and not _within(row, near):
                        continue
                    level, similar = got
                    if similar == search.OTHER_KIND and level == search.SAME and self._also_island(row, query):
                        similar = 1.0
                    metres = None
                    if here is not None and row[search.LAT] is not None:
                        metres = search.sphere_m(here[0], here[1], row[search.LAT], row[search.LON])
                    order = search.rank_key(level, similar, row[search.IMPORTANCE], row[search.NAME],
                                            row[search.ID], search.nearness(metres), row[search.LAYER], metres)
                    mine = best.setdefault(row[search.ID], {})
                    old = mine.get(p)
                    if old is None or order < old[0]:
                        mine[p] = (order, Found(
                            p, row[search.ID], row[search.NAME], row[search.LAYER], row[search.IMPORTANCE],
                            row[search.LAT], row[search.LON], text, row[search.VIA],
                            level, similar), metres)
        ranked = self._ranked(best)
        if inside is None:
            return list(itertools.islice(ranked, limit))
        return self._inside(ranked, inside, limit)

    def _also_island(self, row, query) -> bool:
        """Whether a country, region or county is also the island typed (P6-T123): the index keeps one row for an
        island and a political area of one name on the same land, the area's, so "island of sicily" finds Sicily
        by its region. The stored relationships say so ("same"); asked only of names the same but for the kind."""
        if query.kinds != {"island"} or row[search.LAYER] not in ("countries", "regions", "counties"):
            return False
        return any(search.KIND_OF_LAYER.get(self.layer_of(other)) == "island"
                   for other in self.relationships(row[search.ID]).get("same", ()))

    def _search_candidates(self, pack, query):
        """The rows of a pack a search looks at. By its word list (P5-T13aw), only the names of the rarest words
        typed (mapcore.search.words_to_read), so "spring road" reads the names with "spring" or a word close to
        it, not the million with "road". A row may come twice; search keeps the better match of each feature."""
        words = pack.search_words
        found: dict[str, list] = {}

        def candidates(typed: str) -> list:
            if typed not in found:
                try:
                    entries = pack.search_word_list(search.word_list_record(typed, words["lists"]))
                except DamagedRecord as exc:
                    self._note(exc)
                    entries = []
                found[typed] = search.close_words(typed, entries)
            return found[typed]

        for typed in search.words_to_read(query.words, lambda w: sum(e[1] for e in candidates(w))):
            for _word, count, group, start in candidates(typed):
                try:
                    rows = pack.search_group(group)
                except DamagedRecord as exc:
                    self._note(exc)
                    continue
                yield from rows[start:start + count]

    def _ranked(self, best: dict):
        """The results, best first, from each feature's rows by pack, {id: {pack: (order, Found, metres from here)}}
        (P4-T3c). A feature one pack found is ranked by its row. A feature several packs found is made one
        result (_one_result) only when it may come next: its place can be no better than the best its rows would
        give with its best match and greatest importance, so the records of the features both packs hold are
        read only for those near the top, and the order is the same as if all were read."""
        ready, waiting = [], []
        for by_pack in best.values():
            if len(by_pack) == 1:
                order, found, _near = next(iter(by_pack.values()))
                ready.append((order, found))
            else:
                waiting.append((min(self._one_result(by_pack, p)[0] for p in by_pack), by_pack))
        heapq.heapify(ready)   # orders end with the identifier, so no two are the same
        waiting.sort(key=lambda t: t[0])
        i = 0
        while True:
            while i < len(waiting) and (not ready or waiting[i][0] < ready[0][0]):
                heapq.heappush(ready, self._one_result(waiting[i][1]))
                i += 1
            if not ready:
                return
            yield heapq.heappop(ready)[1]

    def _one_result(self, by_pack: dict, pack: int | None = None) -> tuple[tuple, Found]:
        """One feature's search result from the rows several packs matched, {pack: (order, Found, metres from here)}, as
        (order, Found) (P4-T3c, PLT-4). The match stage gave a feature both packs hold the world's identifier, so
        the packs' rows of one feature share it; an alias is never a row's identifier, so it needs no lookup.

        * Its name, description and point are from the row of the pack whose record is the whole feature, as
          feature() takes (P4-T3b): the world's Hampshire, "Hampshire, England, United Kingdom", not the regional
          pack's part of it; a regional pack's town it holds whole, with the regional pack's finer description.
          Given `pack`, that pack's row instead, with no record read (for _ranked's bound).
        * How well it matched, and the name it was found by, are the best any pack's row gives, so a name only
          one pack has finds it as well as it would alone.
        * Its importance is the most any pack gives it: a pack holding only part of the feature weighs only that
          part, and a pack built without Wikidata gives no weight for Wikimedia sites."""
        if pack is None:
            packs = sorted(by_pack)   # most detailed first, as the store holds them
            first = by_pack[packs[0]][1]
            merged = self._merge(first.id, first.layer)   # cached: few features are in both packs
            pack = merged[0] if merged is not None and merged[0] in by_pack else packs[0]
        _order, found, metres = by_pack[pack]
        matched = min(by_pack.values(), key=lambda t: (-t[1].level, -t[1].similarity))[1]
        importance = max(t[1].importance for t in by_pack.values())
        if (matched.level, matched.similarity) > (found.level, found.similarity):
            found = replace(found, level=matched.level, similarity=matched.similarity, via=matched.via)
        found = replace(found, importance=importance)
        order = search.rank_key(found.level, found.similarity, importance, found.name, found.id,
                                search.nearness(metres), found.layer, metres)
        return order, found

    # The world tree and browsing by category (P3-T9; SRB-3, SRB-4) -------------------------------------------

    def tree_children(self, identifier: str = "world") -> list[tuple[str, str]]:
        """The next level of the world tree under "world" or a feature, as (identifier, English name), by
        name (SRB-3), by the rules of mapcore.store.contents: Russia is under Europe and Asia, Hawaii under the
        United States, and a constituent country, such as England, holds its own areas. A pack that stores the
        tree gives it in one read (P3-T20c, DP194); else the first call scans the feature records of the tree's
        layers once. The rest take no reading."""
        with self._lock:
            if self._tree_children is None:
                self._tree_children = self._read_tree() or self._build_tree()
            named = [(i, self._name(self._tree_rows[i])) for i in self._tree_children.get(identifier, ())]
        return sorted(named, key=lambda t: (t[1].casefold(), t[0]))

    def has_tree_children(self, identifier: str) -> bool:
        """Whether an item of the world tree has anything under it, so the tree can show it as a branch or not."""
        with self._lock:
            if self._tree_children is None:
                self._tree_children = self._read_tree() or self._build_tree()
            return bool(self._tree_children.get(identifier))

    def _read_tree(self) -> dict[str, set] | None:
        """The world tree stored in the packs, each pack's joined; None if any pack has none."""
        if not self._indexes or not all(index.pack.has_contents for index in self._indexes):
            return None
        tree: dict[str, set] = {}
        rows: dict[str, dict] = {}
        for index in self._indexes:
            try:
                stored = index.pack.tree() or {}
            except DamagedRecord as exc:
                self._note(exc)
                return None
            for parent, ids in (stored.get("children") or {}).items():
                tree.setdefault(parent, set()).update(ids)
            for identifier, row in (stored.get("names") or {}).items():
                rows.setdefault(identifier, row)
        if any(i not in rows for ids in tree.values() for i in ids):
            return None
        self._tree_rows = rows
        return tree

    def _build_tree(self) -> dict[str, set]:
        rows: dict[str, dict] = {}
        for index in self._indexes:
            try:
                for rec in index.pack.scan(TREE_LAYERS):
                    rows.setdefault(rec["id"], rec)
            except DamagedRecord as exc:
                self._note(exc)
        tree = contents.build_tree(rows, self.relationships)
        self._tree_rows = contents.tree_names(rows, tree)
        return tree

    def tree_row(self, identifier: str) -> dict | None:
        """What the world tree keeps of an item: for a dispute's item (P3-T26a), its name, claimants, Natural
        Earth's note and how many areas it holds."""
        self.tree_children("world")
        return self._tree_rows.get(identifier)

    def special_areas(self, kind: str, inside: str | None = None) -> list[Found]:
        """The disputed areas or unclaimed areas (kind "disputed" or "unclaimed"), by name, as search results,
        all of them or only those the stored relationships put inside, partly inside or crossing a feature.
        Disputed areas are one for each dispute (P3-T26a, DP205): the largest of its areas there, named and
        described by the dispute, so Enter goes to that area."""
        out = []
        for identifier, name in self.tree_children("special:" + kind):
            members = self.tree_children(identifier) if identifier.startswith(contents.DISPUTE_PREFIX) else [(identifier, name)]
            for member, member_name in members:
                rec = self.feature(member)
                point = rec.record.get("point") if rec is not None else None
                out.append(Found(0, member, member_name, rec.layer if rec is not None else "countries", 0,
                                 point[1] if point else None, point[0] if point else None, name, "", 0, 1.0))
        if inside is not None:
            out = self._inside(out, inside, len(out))
        if kind != "disputed":
            return out
        largest: dict[str, tuple[float, Found]] = {}
        for f in out:
            rec = self.feature(f.id)
            size = rec.area_km2 if rec is not None else 0.0
            if f.description not in largest or size > largest[f.description][0]:
                largest[f.description] = (size, f)
        grouped = [replace(f, name=dispute) for dispute, (_s, f) in largest.items()]
        return sorted(grouped, key=lambda f: (f.name.casefold(), f.id))

    def browse(self, layer: str, identifier: str) -> list[Found]:
        """Every feature of a layer inside a feature, fully or partly, or crossing it (SRB-4), by name, with no
        limit by zoom: such as every lake in Finland. For an area of the tree's layers, a pack that stores what
        each holds gives their feature numbers in one read (P3-T20c, DP194). Otherwise the layer's feature records
        are read in a scan, each first tested against the feature's box, and only the ones that may be inside
        have their stored relationships read."""
        holder = self.feature(identifier)
        if holder is None:
            return []
        if not contents.water_may_hold(holder.layer, layer):   # water holds only water and islands (P3-T29d)
            return []
        box = holder.record.get("bbox")
        out: list[Found] = []
        seen: set[str] = set()

        def found(p: int, rec: dict, partly: bool) -> None:
            if rec["id"] in seen:
                return
            seen.add(rec["id"])
            point = rec.get("point")
            name = self._name(rec)
            # A feature only partly inside says so: "Kazakhstan, partly in Europe" (P3-T25b, DP204).
            description = say("contains.partly_name", name=name, holder=holder.name) if partly else name
            out.append(Found(p, rec["id"], name, layer, 0, point[1] if point else None,
                             point[0] if point else None, description, "", 0, 1.0))

        isles = holder.layer in contents.WATER_HOLDERS and layer in contents.ISLE_LAYERS
        if isles:
            # The islands in a water by their shore come from its shores (P3-T32g); the layer is read through only
            # for islands inside its area by the stored relationships, such as those a lake's outline leaves in.
            for i in self.water_islands(identifier):
                rec = self.feature(i)
                if rec is not None and rec.layer == layer:
                    found(rec.pack, rec.record, False)
            if not self.relationships(identifier).get("counts", {}).get(layer):
                out.sort(key=lambda f: (f.name.casefold(), f.id))
                return out
        # Another pack's features of a layer the holder's own pack answers for are not listed (P4-T3b): what
        # Contains counts is what browsing lists.
        others = len(self._holding(identifier)) > 1
        authority = self._authority(holder.pack, holder.record) if others else frozenset()
        for p, index in enumerate(self._indexes):
            pack = index.pack
            if p != holder.pack and layer in authority:
                continue
            try:
                held = pack.holds(identifier) if holder.layer in contents.HOLDER_LAYERS else None
                if held is not None:
                    numbers, partly = held.get(layer, ((), set()))
                    for number in numbers:
                        rec = pack.feature(number)
                        if rec["layer"] == layer and rec["id"] != identifier:
                            found(p, rec, number in partly)
                    continue
                for rec in pack.scan((layer,)):
                    if rec["id"] == identifier or (box is not None and rec.get("bbox") is not None
                                                   and not _boxes_meet(box, rec["bbox"])):
                        continue
                    rel = self.relationships(rec["id"])
                    if identifier in contents.holders(rel, layer):
                        found(p, rec, contents.partly_in(rel, identifier, layer))
            except DamagedRecord as exc:
                self._note(exc)
        out.sort(key=lambda f: (f.name.casefold(), f.id))
        return out

    def water_islands(self, identifier: str) -> list[str]:
        """The islands in a sea, an ocean or a lake by their shore (P3-T32g, contents.waters_round), in the order of
        its stored "shores": the islands on its shores at least SHORE_SHARE of whose outline is on it. Worked out
        once for each water, then remembered. Empty for land."""
        return self._water_isles(identifier)[0]

    def _water_isles(self, identifier: str) -> tuple[list[str], int, int]:
        got = self._isles.get(identifier)
        if got is not None:
            return got
        if self.layer_of(identifier) not in contents.WATER_HOLDERS:
            return [], 0, 0
        ids = [i for i, _km in self.relationships(identifier).get("shores", ())
               if self.layer_of(i) in contents.ISLE_LAYERS]
        rels = self._relationships_many(ids)
        isles, not_held, not_counted = [], 0, 0
        for i in ids:
            rel = rels.get(i, {})
            if identifier in contents.waters_round(rel):
                isles.append(i)
                not_held += identifier not in rel.get("in", ())
                not_counted += identifier not in contents.holders(rel)   # what the stored counts took in
        got = self._isles[identifier] = (isles, not_held, not_counted)
        return got

    def _relationships_many(self, identifiers) -> dict[str, dict]:
        """relationships() of many features, without keeping every pack record they are in (Pack.relationships_passing)."""
        out: dict[str, dict] = {}
        left = list(identifiers)
        if len(self._indexes) > 1:   # several packs: each as relationships() gives it, merged (P4-T3b)
            return {i: self.relationships(i) for i in left}
        for index in self._indexes:
            pack = index.pack
            try:
                mine = [i for i in left if index.layer_of_id(i) is not None]   # no feature record is read
                out.update(pack.relationships_passing(mine))
            except DamagedRecord as exc:
                self._note(exc)
                continue
            left = [i for i in left if i not in out]
        return out

    def contents_counts(self, identifier: str) -> tuple[dict, dict | None]:
        """How many features of each layer a feature holds, as Ctrl+Shift+F and hierarchy mode's Down say them: the
        stored "counts" (inside fully or partly) and "held" (wholly inside; None for a pack written before it), with
        the islands in a water by their shore added (P3-T32g), which a pack written before it leaves out; a pack
        whose manifest says islands_in_water has them already."""
        rel = self.relationships(identifier)
        counts, held = dict(rel.get("counts", {})), (dict(rel["held"]) if "held" in rel else None)
        if all(index.pack.manifest.get("islands_in_water") for index in self._indexes):
            return counts, held   # a pack written from P3-T32g on stores them so
        isles, not_held, not_counted = self._water_isles(identifier)
        if isles:
            layer = contents.ISLE_LAYERS[0]
            if not_counted:
                counts[layer] = counts.get(layer, 0) + not_counted
            if held is not None and not_held:
                held[layer] = held.get(layer, 0) + not_held
        return counts, held

    def count_wholly_in(self, holder: Area, identifiers, held: dict | None = None) -> int:
        """How many of the features are wholly inside the holder (wholly_in_ids)."""
        return len(self.wholly_in_ids(holder, identifiers, held))

    def wholly_in_ids(self, holder: Area, identifiers, held: dict | None = None) -> list[str]:
        """Those of the features wholly inside the holder, in their order, as Contained by's report holds those its
        heading leaves out (P4-T17ba1; P4-T17a counted them), reading no feature record where it can: a pack that stores what each area of the tree's layers
        holds (holds/G) answers for the features it has, those inside it and not only partly; any other feature
        is inside when its box, from the feature table, lies wholly in the holder's shape (P4-T17g), with no record
        read (P4-T17q): reading the relationships of the South Downs' thousands took 10 of Contains' 16 seconds.
        Near enough for "about": the stored contents count the same land as inside too (contents.partly_in), and a
        feature whose box only crosses the holder's edge is not counted. `held` is held_numbers, if read."""
        by_shape: list[str] = []
        held = self.held_numbers(holder) if held is None else held
        inside_ids: set[str] = set()
        every_id = [i for i in dict.fromkeys(identifiers) if i != holder.id]
        for identifier in every_id:
            inside = None
            for p, (every, partly) in held.items():
                try:
                    number = self._indexes[p].pack.feature_number(identifier)
                except DamagedRecord:
                    continue
                if number is not None:
                    inside = _sorted_has(every, number) and not _sorted_has(partly, number)
                    break
            if inside is None:
                by_shape.append(identifier)   # by its box (P4-T17q)
            elif inside:
                inside_ids.add(identifier)
        if by_shape:
            by_shape = self._stored_in_holder(holder, by_shape, inside_ids)
        if by_shape:
            found = self._boxes_in_holder(holder, self._table_boxes(by_shape))[0]
            inside_ids.update(by_shape[k] for k in np.flatnonzero(found).tolist())
        return [i for i in every_id if i in inside_ids]

    def _stored_in_holder(self, holder: Area, identifiers: list[str], inside_ids: set[str]) -> list[str]:
        """For wholly_in_ids: the features a pack holds together with the holder are decided by what that pack
        stores, the build's "in" from the real shapes, as Contained by's own list decides them (_wholly_in_current);
        those inside are added to inside_ids. The rest, which no pack holds with the holder, are returned, for their
        boxes to decide. A box alone misjudged a sea place made from a large area: the Gulf of Saint-Malo's point
        lies among the Channel Islands, though the gulf is far larger than they are (P4-T17f, P4-T17au)."""
        left = list(identifiers)
        for p in sorted(self.packs_of(holder.id)):
            pack = self._indexes[p].pack
            mine, others = [], []
            for identifier in left:
                try:
                    (mine if pack.feature_number(identifier) is not None else others).append(identifier)
                except DamagedRecord:
                    others.append(identifier)
            if not mine:
                continue
            try:
                rels = pack.relationships_passing(mine)
            except DamagedRecord as exc:
                self._note(exc)
                continue
            for identifier in mine:
                if contents.wholly_in(rels.get(identifier, {}), holder.id, self.layer_of(identifier)):
                    inside_ids.add(identifier)
            left = others
        return left

    def held_numbers(self, holder: Area) -> dict[int, tuple[np.ndarray, np.ndarray]]:
        """What the packs holding an area of the tree's layers store as inside it (holds/G), by pack: (the feature
        numbers inside it fully or partly, or the same land; those only partly), each sorted (Pack.holds_numbers).
        Only from a pack that holds the area and stores them; empty for an area of another layer (P4-T17q), and for
        one holding more than HELD_READ_MOST, whose list takes longer to read than it saves: England's 6.3 million
        took 3 seconds, where Somerset's 100,000 take 30 milliseconds."""
        if holder.layer not in contents.HOLDER_LAYERS:
            return {}
        rel = self.relationships(holder.id)
        if sum((rel.get("held") or rel.get("counts") or {}).values()) > HELD_READ_MOST:
            return {}
        out = {}
        for p in sorted(self.packs_of(holder.id)):
            try:
                got = self._indexes[p].pack.holds_numbers(holder.id)
            except DamagedRecord as exc:
                self._note(exc)
                continue
            if got is not None:
                out[p] = got
        return out

    def held_ids(self, holder: Area, layers) -> list[str]:
        """The identifiers of every feature of these layers wholly inside the holder, whatever the scale or the map
        window: what Contained by's Run report holds when its heading says "5 of 86 shown" (DP338). From what the
        packs store for an area of the tree's layers, with no record read; for any other holder, by browse."""
        out: list[str] = []
        layers = [x for x in layers if contents.water_may_hold(holder.layer, x)]
        others = len(self._holding(holder.id)) > 1
        authority = self._authority(holder.pack, holder.record) if others else frozenset()
        stored = {}
        if holder.layer in contents.HOLDER_LAYERS:
            for p in sorted(self.packs_of(holder.id)):
                try:
                    stored[p] = self._indexes[p].pack.holds_numbers(holder.id)
                except DamagedRecord as exc:
                    self._note(exc)
        if not stored or any(got is None for got in stored.values()):
            return [f.id for x in layers for f in self.browse(x, holder.id) if f.description == f.name]
        for p, (every, partly) in stored.items():
            index = self._indexes[p]
            numbers, _boxes = index.boxes
            rows = np.setdiff1d(every, partly)
            rows = rows[rows < len(numbers)]
            rows = rows[numbers[rows] == rows]
            names, codes = index.layer_codes()
            wanted = np.array([n in layers and (p == holder.pack or n not in authority) for n in names] or [False])
            out.extend(index.ids[rows[wanted[codes[rows]]]].tolist())
        return [i for i in dict.fromkeys(out) if i != holder.id]

    def length_km(self, area: Area) -> float:
        """A line's length over the Earth, measured on its exact shapes, every branch counted (DP338). Kept once
        measured: the Mississippi takes some 60 milliseconds to read. A line a regional pack cuts is as long as
        the pack holds it."""
        got = self._lengths.get(area.id)
        if got is None:
            import shapely

            from mapcore.store.network import _sphere_m

            own, metres = area.record.get("bbox"), 0.0
            if own is not None:
                parts = self._parts(area, [(w, own[1], e, own[3]) for w, e in _intervals(own[0], own[2])])
                coords, part = shapely.get_coordinates(shapely.get_parts(parts), return_index=True)
                if len(coords) > 1:
                    same = part[1:] == part[:-1]
                    metres = float(_sphere_m(coords[:-1, 1], coords[:-1, 0], coords[1:, 1], coords[1:, 0])[same].sum())
            got = self._lengths[area.id] = metres / 1000.0
        return got

    PLACES_LOOKED_AT = 300   # largest_places: among the places shown from the widest scales; the 25 of most people
    # were all in the first 150 in the United States, France and Europe (P6-T123)

    def places_inside(self, holder: Area, layer: str, most: int | None = None) -> list[str]:
        """The places of a layer of points wholly inside an area, whatever the scale or the map window, those shown
        from the widest scale first (P6-T123). The places in its box come from the feature table; which are inside
        is asked in batches (wholly_in_ids), until there are `most`, as asking of all of Great Britain's, an island
        whose contents are not stored, takes 2.5 seconds."""
        box = holder.record.get("bbox")
        if box is None:
            return []
        west, south, east, north = box
        span = east - west if east >= west else east - west + 360.0
        rows_of, scales, every_scale = [], [], True
        for index in self._indexes:
            numbers, boxes = index.boxes
            names, codes = index.layer_codes()
            if layer not in names:
                continue
            rows = np.flatnonzero(codes == names.index(layer))
            lons, lats = boxes[rows, 0], boxes[rows, 1]
            rows = rows[((lons - west) % 360.0 <= span) & (lats >= south) & (lats <= north)]
            shown_from = getattr(index._table, "shown_from", None)
            if shown_from is None:
                every_scale = False
                scale = np.zeros(len(rows))
            else:
                found = numbers[rows]
                known = (found >= 0) & (found < len(shown_from))
                scale = np.zeros(len(rows))
                scale[known] = shown_from[found[known]]
            rows_of.extend(index.ids[rows].tolist())
            scales.append(scale)
        if not rows_of:
            return []
        if not every_scale:
            most = None   # nothing says which are likely the largest, so all of them
        order = np.argsort(-np.concatenate(scales), kind="stable").tolist()
        ids = list(dict.fromkeys(rows_of[k] for k in order))
        held = self.held_numbers(holder)
        if most is None:
            return self.wholly_in_ids(holder, ids, held)
        out: list[str] = []
        for start in range(0, len(ids), most):
            out += self.wholly_in_ids(holder, ids[start:start + most], held)
            if len(out) >= most:
                break
        return out

    def largest_places(self, holder: Area, layer: str) -> list[str]:
        """The places of a layer wholly inside an area, most people first, one with no population last (P6-T123):
        among PLACES_LOOKED_AT of them at least, those shown from the widest scales, so Europe's 18,411 towns are not
        all read. Enough for a list's first few, not an order of them all."""
        from mapcore.describe.describer import population

        people = {}
        for identifier in self.places_inside(holder, layer, self.PLACES_LOOKED_AT):
            area = self.feature(identifier)
            if area is not None:
                people[identifier] = population(area.record) or 0.0
        return sorted(people, key=lambda i: -people[i])

    AREA_OF_WIDTH = 1.5   # largest_first: an area is at most this many times its width squared

    def largest_first(self, identifiers, how: str, most: int = 100) -> list[str]:
        """The features largest first (DP338), or smallest first by "area_up" and "length_up" (_smallest_first). By "length", in the order of their width in the feature table, how far
        they reach end to end, with no record read: the caller measures the lengths of the few it lists. By "area",
        the `most` largest in true order of area, then the rest by width. Records are read widest first, in batches,
        only until no narrower area can be among the largest."""
        identifiers = list(dict.fromkeys(identifiers))
        widths, where = np.zeros(len(identifiers)), {}
        for k, identifier in enumerate(identifiers):
            holding = self._holding(identifier)
            for p, number in holding:
                table = self._indexes[p].sizes[0]
                if 0 <= number < len(table) and np.isfinite(table[number]):
                    widths[k] = max(widths[k], table[number])
            if len(holding) == 1:
                where[k] = holding[0]
        if how.endswith("_up"):
            return self._smallest_first(identifiers, how, widths, where)
        order = np.argsort(-widths, kind="stable").tolist()
        if how != "area":
            return [identifiers[k] for k in order]
        areas: dict[int, float] = {}
        done = 0
        while done < len(order):
            batch = order[done:done + 500]
            if len(areas) >= most and self.AREA_OF_WIDTH * widths[batch[0]] ** 2 < sorted(areas.values())[-most]:
                break
            areas.update(self._areas_of(identifiers, batch, where))
            done += len(batch)
        first = sorted(order[:done], key=lambda k: -areas[k])
        return [identifiers[k] for k in first + order[done:]]

    def _smallest_first(self, identifiers: list[str], how: str, widths, where) -> list[str]:
        """The features smallest first (P6-T104), one with no size last. "length_up" is by width, as "length" is.
        "area_up" reads every area, as a narrow box says nothing of how small a feature long and thin or round is."""
        if how == "area_up":
            areas = self._areas_of(identifiers, range(len(identifiers)), where)
            sizes = np.array([areas[k] for k in range(len(identifiers))], dtype=np.float64)
        else:
            sizes = widths
        return [identifiers[k] for k in np.lexsort((sizes, sizes <= 0.0)).tolist()]

    def _areas_of(self, identifiers: list[str], places, where: dict[int, tuple[int, int]]) -> dict[int, float]:
        """The area in square kilometres of the features at these places in the list, 0 for none. `where` has the
        (pack, number) of those one pack alone holds; their records are read together."""
        areas: dict[int, float] = {}
        by_pack: dict[int, list[int]] = {}
        for k in places:
            areas[k] = 0.0
            if k in where:
                by_pack.setdefault(where[k][0], []).append(k)
            else:   # in several packs: the whole feature's size, not that of a regional pack's part of it
                whole = self.feature(identifiers[k])
                areas[k] = float(whole.record.get("area_km2") or 0.0) if whole is not None else 0.0
        for p, ks in by_pack.items():
            try:
                records = self._indexes[p].pack.features_of([where[k][1] for k in ks])
            except DamagedRecord as exc:
                self._note(exc)
                continue
            for k in ks:
                areas[k] = float((records.get(where[k][1]) or {}).get("area_km2") or 0.0)
        return areas

    MEASURED = 1000   # size_order: the lines measured; England's roads take some 12 milliseconds each

    def size_order(self, identifiers, how: str, batch: int = 2000):
        """A generator that works out the whole list's order by size, for a report (P6-T65): it yields None after
        each part of the work, so the caller can stop or let something else run, and last the places in the list,
        largest first. By "area", every area, read in feature number order so each feature group is read once. By
        "length", the MEASURED lines that reach farthest end to end by their measured length, then the rest in the
        order of how far they reach."""
        identifiers = list(identifiers)
        if how == "area":
            where = {}
            for k, identifier in enumerate(identifiers):
                holding = self._holding(identifier)
                if len(holding) == 1:
                    where[k] = holding[0]
            places = sorted(range(len(identifiers)), key=lambda k: where.get(k, (-1, k)))
            areas: dict[int, float] = {}
            for start in range(0, len(places), batch):
                areas.update(self._areas_of(identifiers, places[start:start + batch], where))
                yield None
            yield sorted(range(len(identifiers)), key=lambda k: -areas[k])
            return
        place = {identifier: k for k, identifier in enumerate(identifiers)}
        widest = [place[i] for i in self.largest_first(identifiers, how)]
        lengths: dict[int, float] = {}
        for k in widest[:self.MEASURED]:
            line = self.feature(identifiers[k])
            lengths[k] = self.length_km(line) if line is not None else 0.0
            yield None
        yield sorted(lengths, key=lambda k: -lengths[k]) + widest[self.MEASURED:]

    def not_held(self, held: dict[int, tuple[np.ndarray, np.ndarray]], identifier: str) -> bool:
        """Whether, by held_numbers, a feature is surely not inside the area: every pack holding the feature stores
        what the area holds, and none lists it (P4-T17q). So Contains reads no relationships of a feature outside
        Somerset whose box meets Somerset's. False where any pack holding it does not say."""
        if not held:
            return False
        holding = self._holding(identifier)
        return bool(holding) and all(p in held and not _sorted_has(held[p][0], n) for p, n in holding)

    def surely_held(self, held: dict[int, tuple[np.ndarray, np.ndarray]], identifier: str) -> bool:
        """Whether, by held_numbers, a feature one pack alone holds is inside the area and not only partly: its
        stored "in" or "same" holds the area, or it crosses it (P4-T17q). For an area or a place, the caller leaves
        out the same land, from the area's own "same", and has it wholly inside with no relationships of its own
        read."""
        holding = self._holding(identifier)
        if len(holding) != 1 or holding[0][0] not in held:
            return False
        p, number = holding[0]
        every, partly = held[p]
        return _sorted_has(every, number) and not _sorted_has(partly, number)

    def crossings(self, identifier: str) -> list[list]:
        """The lines crossing a line (P4-T17au, DP240), from the most detailed pack holding it that stores any: each
        [the other line's identifier, longitude, latitude, kind or None, by] (Pack.crossings). Empty for a line
        with none, or packs written before."""
        for p, _n in self._holding(identifier):
            try:
                got = self._indexes[p].pack.crossings(identifier)
            except DamagedRecord as exc:
                self._note(exc)
                continue
            if got:
                return got
        return []

    def packs_of(self, identifier: str) -> frozenset:
        """The packs holding a feature (P4-T17g). Two features no pack holds both of, such as Exmoor of the world
        pack's mountain ranges and a village of the England pack, have nothing stored about each other."""
        return frozenset(p for p, _n in self._holding(identifier))

    def wholly_in_by_shape(self, holder: Area, areas) -> set[str]:
        """The identifiers of those features wholly inside the holder by their shapes, for features no pack holds
        together with the holder, so no stored relationship says (P4-T17g, INF-4): a village of the England pack
        inside Exmoor of the world pack. A place is inside when its point is; a line or area when its box lies
        wholly in the holder, or else when at least FULL_SHARE of it does, on its real shape from its pack tiles,
        as the build allows 0.5 percent. The holder's shape is read only where the features' boxes are."""
        import shapely

        areas = [a for a in areas if a.record.get("bbox") is not None]
        if not areas:
            return set()
        boxes = np.array([a.record["bbox"] for a in areas], dtype=np.float64).reshape(-1, 4)
        inside, edge, land = self._boxes_in_holder(holder, boxes)
        out = {areas[k].id for k in np.flatnonzero(inside).tolist()}
        for k in np.flatnonzero(edge).tolist():
            a = areas[k]
            parts = [g for g in self._parts(a, [tuple(boxes[k])]) if not g.is_empty]
            if not parts:
                continue
            shape = shapely.union_all(parts)
            dim = shapely.get_dimensions(shape)
            with self._shapes:   # the holder's shape is prepared, and shared (see __init__)
                if dim == 0:
                    share = 1.0 if shapely.covers(land, shape) else 0.0
                else:
                    measure = shapely.area if dim == 2 else shapely.length
                    whole = float(measure(shape))
                    share = float(measure(shapely.intersection(shape, land))) / whole if whole > 0 else 0.0
            if share >= FULL_SHARE:
                out.add(a.id)
        return out

    def nearest_boxes(self, identifiers, lat: float, lon: float, limit: int) -> list[int]:
        """The places in `identifiers` of the `limit` features whose boxes, from the feature table with no record
        read, come nearest the point, in their own order (P4-T17q): how a long list, such as the Baltic Sea's 29,972
        islands, is cut to the nearest before any record is read or shape measured. A feature not found comes last."""
        if len(identifiers) <= limit:
            return list(range(len(identifiers)))
        boxes = self._table_boxes(identifiers)
        gap = self._box_distance_m(boxes, lat, geodesy.wrap_lon(lon))
        gap[(boxes[:, 0] == 1.0) & (boxes[:, 1] == 0.0) & (boxes[:, 2] == -1.0) & (boxes[:, 3] == 0.0)] = np.inf
        return sorted(np.argsort(gap, kind="stable")[:limit].tolist())

    def boxes_outside(self, holder: Area, identifiers) -> set[str]:
        """Those features whose boxes, from the feature table, lie within the holder's box but do not meet its shape
        at all, so they cannot be inside it, nor stored as inside it (P4-T17q): what Contains need not read the
        relationships of. The South Downs, 140 kilometres long and narrow, have thousands of features inside their
        box and outside the park. A box reaching beyond the holder's box is not decided here."""
        identifiers = list(identifiers)
        if not identifiers:
            return set()
        boxes = self._table_boxes(identifiers)
        own = holder.record.get("bbox")
        if own is None:
            return set()
        inside, edge, land = self._boxes_in_holder(holder, boxes)
        if land.is_empty:
            return set()
        usable = boxes[:, 0] <= boxes[:, 2]
        usable &= (boxes[:, 1] >= own[1]) & (boxes[:, 3] <= own[3])
        if own[0] <= own[2]:
            usable &= (boxes[:, 0] >= own[0]) & (boxes[:, 2] <= own[2])
        else:
            usable &= (boxes[:, 0] >= own[0]) | (boxes[:, 2] <= own[2])
        # A flat box, as of a line along a parallel, is not decided; a box of one point is.
        usable &= (boxes[:, 0] == boxes[:, 2]) == (boxes[:, 1] == boxes[:, 3])
        return {identifiers[k] for k in np.flatnonzero(usable & ~inside & ~edge).tolist()}

    def names_and_boxes(self, identifiers) -> tuple[list, np.ndarray]:
        """Each feature's name, as the Names setting chooses (None for one not found), and its box from the feature
        table, for a report of thousands (P4-T17ba). The records are read from the first pack holding each, group by
        group (Pack.features_of), with no relationships read or shape measured: names are the same in every pack."""
        identifiers = list(identifiers)
        by_pack: dict[int, list[tuple[int, int]]] = {}
        boxes = np.tile(np.array([1.0, 0.0, -1.0, 0.0]), (len(identifiers), 1))
        for k, identifier in enumerate(identifiers):
            for p, number in self._holding(identifier)[:1]:
                by_pack.setdefault(p, []).append((k, number))
                numbers, table_boxes = self._indexes[p].boxes
                if 0 <= number < len(numbers) and numbers[number] == number:
                    boxes[k] = table_boxes[number]
        names: list = [None] * len(identifiers)
        for p, rows in by_pack.items():
            try:
                records = self._indexes[p].pack.features_of([n for _k, n in rows])
            except DamagedRecord as exc:
                self._note(exc)
                continue
            for k, number in rows:
                record = records.get(number)
                if record is not None:
                    names[k] = self.naming.name_of(record)
        return names, boxes

    def centres_of(self, identifiers) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Each feature's centre as (lats, lons, found), from its pack's feature table, with no record read: what a
        report's distances and bearings are measured to (P4-T17ad). An area's centre is the point the build stored,
        where Within and Enter go too; a pack whose table is damaged gives its box's centre. found is
        False for a feature no pack holds."""
        identifiers = list(identifiers)
        lats, lons = np.zeros(len(identifiers)), np.zeros(len(identifiers))
        found = np.zeros(len(identifiers), dtype=bool)
        for k, identifier in enumerate(identifiers):
            for p, number in self._holding(identifier)[:1]:
                numbers, boxes = self._indexes[p].boxes
                if not (0 <= number < len(numbers) and numbers[number] == number):
                    continue
                points = self._indexes[p].points
                lon, lat = points[number] if points is not None else box_centre_of(boxes[number])
                lats[k], lons[k], found[k] = lat, lon, True
        return lats, lons, found

    LIKE_SHARE = 0.2     # box_like: the least share of the box's width and of its height
    LIKE_MARGIN = 0.1    # box_like: how far outside the box, as a share of its width or height

    def box_like(self, box, layers) -> bool:
        """Whether a feature of the given layers has a box like this one (west, south, east, north), from the feature
        tables, with no record read (P4-T17ab): inside it, give or take a tenth of its width and height, and at least
        a fifth of its width and of its height. An island that is the same land as a county has one, so the county's
        relationships are read only when this is so. Jersey's island is 69% of its country's width and 28% of its
        height, as the country reaches out to reefs."""
        if not box or len(box) < 4:
            return False
        w, s, e, n = (float(v) for v in box[:4])
        if e < w:
            return True   # across the date line: not looked at here, so the relationships are read
        mx, my = self.LIKE_MARGIN * (e - w), self.LIKE_MARGIN * (n - s)
        least_w, least_h = self.LIKE_SHARE * (e - w), self.LIKE_SHARE * (n - s)
        key = tuple(sorted(layers))
        for p, index in enumerate(self._indexes):
            got = self._like_boxes.get((p, key))
            if got is None:
                names, codes = index.layer_codes()
                wanted = np.array([name in key for name in names] or [False])
                _numbers, boxes = index.boxes
                mine = boxes[wanted[codes]]   # by a table of the layer codes, as np.isin took most of a second
                mine = mine[np.argsort(mine[:, 0], kind="stable")]
                got = self._like_boxes[(p, key)] = (np.ascontiguousarray(mine[:, 0]), mine)
            west, mine = got
            lo, hi = np.searchsorted(west, [w - mx, e + mx - least_w], side="left")
            if hi <= lo:
                continue
            b = mine[lo:hi]
            if np.any((b[:, 1] >= s - my) & (b[:, 2] <= e + mx) & (b[:, 3] <= n + my)
                      & (b[:, 2] - b[:, 0] >= least_w) & (b[:, 3] - b[:, 1] >= least_h)):
                return True
        return False

    def names_of(self, identifiers, cancelled=None, batch: int = 4000) -> list:
        """Each feature's name, as the Names setting chooses (None for one not found), for a report's names read in
        the background (P4-T17ba1). Read in feature number order, a batch of records at a time, so each feature group
        is read once; `cancelled`, asked between batches, stops it with Cancelled."""
        identifiers = list(identifiers)
        rows: list[tuple[int, int, int]] = []   # (pack, number, place in identifiers)
        for k, identifier in enumerate(identifiers):
            for p, number in self._holding(identifier)[:1]:
                rows.append((p, number, k))
        rows.sort()
        names: list = [None] * len(identifiers)
        for start in range(0, len(rows), batch):
            if cancelled is not None and cancelled():
                raise Cancelled()
            chunk = rows[start:start + batch]
            by_pack: dict[int, list[tuple[int, int]]] = {}
            for p, number, k in chunk:
                by_pack.setdefault(p, []).append((k, number))
            for p, got in by_pack.items():
                try:
                    records = self._indexes[p].pack.features_of([n for _k, n in got])
                except DamagedRecord as exc:
                    self._note(exc)
                    continue
                for k, number in got:
                    record = records.get(number)
                    if record is not None:
                        names[k] = self.naming.name_of(record)
        return names

    def _table_boxes(self, identifiers) -> np.ndarray:
        """Each feature's box from its pack's feature table, with no record read; a feature not found has a box
        across the 180 degree line, which _boxes_in_holder leaves out."""
        out = np.tile(np.array([1.0, 0.0, -1.0, 0.0]), (len(identifiers), 1))
        for k, identifier in enumerate(identifiers):
            for p, number in self._holding(identifier)[:1]:
                numbers, boxes = self._indexes[p].boxes
                if 0 <= number < len(numbers) and numbers[number] == number:
                    out[k] = boxes[number]
        return out

    def _boxes_in_holder(self, holder: Area, boxes: np.ndarray):
        """For boxes (west, south, east, north), whether each lies wholly in the holder's shape (a box of one point:
        whether its point does), and whether each only meets its edge; with the holder's shape where the boxes are.
        A box across the 180 degree line is neither, nor is one reaching outside the holder's own box, which cannot
        be wholly inside it: so Europe, whose box meets Exmoor's, is never read whole."""
        import shapely

        inside = np.zeros(len(boxes), bool)
        edge = np.zeros(len(boxes), bool)
        own = holder.record.get("bbox")
        usable = boxes[:, 0] <= boxes[:, 2]
        if own is not None:
            usable &= (boxes[:, 1] >= own[1]) & (boxes[:, 3] <= own[3])
            if own[0] <= own[2]:
                usable &= (boxes[:, 0] >= own[0]) & (boxes[:, 2] <= own[2])
            else:   # the holder's box crosses the 180 degree line
                usable &= (boxes[:, 0] >= own[0]) | (boxes[:, 2] <= own[2])
        if own is None or not usable.any():
            return inside, edge, shapely.GeometryCollection()
        b = boxes[usable]
        pad = 1e-6   # about 10 cm, so the region round one place, or one line along a parallel, is not empty
        region = (float(b[:, 0].min()) - pad, float(b[:, 1].min()) - pad, float(b[:, 2].max()) + pad,
                  float(b[:, 3].max()) + pad)
        key = (holder.id, tuple(round(v, 6) for v in region))
        land = self._holder_land.get(key)
        if land is None:
            pieces = [self._land_in(holder, m) for m in _meet_boxes(region, own)]
            land = shapely.union_all([g for g in pieces if not g.is_empty]) if pieces else None
            if land is None or land.is_empty:
                land = shapely.GeometryCollection()
            shapely.prepare(land)
            with self._lock:
                if len(self._holder_land) >= 4:
                    self._holder_land.pop(next(iter(self._holder_land)))   # the oldest
                self._holder_land[key] = land
        if land.is_empty:
            return inside, edge, land
        rows = np.flatnonzero(usable)
        point = (b[:, 0] == b[:, 2]) & (b[:, 1] == b[:, 3])
        with self._shapes:
            if point.any():
                inside[rows[point]] = shapely.intersects_xy(land, b[point, 0], b[point, 1])
            if (~point).any():
                rest = b[~point]
                cells = shapely.box(rest[:, 0], rest[:, 1], rest[:, 2], rest[:, 3])
                within = shapely.contains(land, cells)
                inside[rows[~point]] = within
                edge[rows[~point]] = ~within & shapely.intersects(land, cells)
        return inside, edge, land

    # Within a distance of a feature (P3-T10a, INF-9) ---------------------------------------------------------

    def within_distance(self, layer: str, identifier: str, metres: float) -> list[tuple[Found, float]]:
        """Every feature of a layer within `metres` of a feature, with its distance, nearest first, then by name
        (INF-9: "towns within 10 km of Hampshire"). A feature inside it, crossing it, overlapping it or sharing a
        border with it is at 0 by the stored relationships, with no shape read. For the rest, only the features
        whose boxes come within reach of the feature's box are looked at, and only the pack tiles there are read:
        a point is measured to the feature's nearest point on the ellipsoid, as Nearby measures; a line or an
        area by the nearest points of the two shapes in a flat view round them, then on the ellipsoid."""
        holder = self.feature(identifier)
        if holder is None or metres < 0:
            return []
        mine = self.relationships(identifier)
        touching = set(mine.get("in", ())) | set(mine.get("same", ())) | set(mine.get("crosses", ())) \
            | set(mine.get("crossed_by", ())) | set(mine.get("along", ())) \
            | {x[0] for x in (*mine.get("partly", ()), *mine.get("overlaps", ()), *mine.get("next", ()))}
        near_km = {i: km for i, km in mine.get("near", ())}
        reach = _grown_boxes(holder.record["bbox"], metres)
        point_layer = self._geometry_of(layer) == "point"
        out: list[tuple[Found, float]] = []
        seen: set = set()   # a feature both packs hold, once (P4-T3b)
        for p, index in enumerate(self._indexes):
            numbers, boxes = index.boxes
            _widths, layers = index.sizes
            keep = (layers == layer) & _boxes_reach(boxes, reach)
            for k in np.nonzero(keep)[0].tolist():
                area = self._area(p, int(numbers[k]), merged=False)   # measured on pack p's own shapes
                if area is None or area.id == identifier or area.id in seen:
                    continue
                seen.add(area.id)
                distance = self._distance_to(p, holder, area, metres, touching, near_km, point_layer, reach)
                if distance is None or distance > metres:
                    continue
                rec = (self._area(p, int(numbers[k])) or area).record   # one feature's record (P4-T3b)
                point = rec.get("point")
                name = self._name(rec)
                out.append((Found(p, area.id, name, layer, 0, point[1] if point else None,
                                  point[0] if point else None, name, "", 0, 1.0), distance))
        out.sort(key=lambda t: (t[1], t[0].name.casefold(), t[0].id))
        return out

    def barely_parted(self, identifier: str) -> bool:
        """Whether an unnamed island is land that bigger land of its own country comes within PARTED_M of, across
        a canal or a creek, so it is not said as "Unnamed island" (P3-T32e, DP87, DP169). Ceuta's old town, cut
        off by a moat 20 metres wide, the Peloponnese, cut off by the Corinth Canal, and Cape Ann are; an unnamed
        island 1 kilometre off the coast, or with only rocks beside it, is not. The bigger land is an island
        bigger than this one, or land with no island that has MAINLAND_KM2 or more within MAINLAND_M of the
        gap, which is a continent's, as smaller land with no name has no island (DP169). Worked out from the pack
        tiles round the island once, then remembered. A named island is never barely parted."""
        found = self._parted.get(identifier)
        if found is None:
            found = self._parted[identifier] = self._barely_parted(identifier)
        return found

    def _barely_parted(self, identifier: str) -> bool:
        """barely_parted, worked out from the pack tiles, without joining any shape: a country such as Greece is
        large, and joining it made the Peloponnese take 2 seconds. Each pack tile part of the country near the
        island, the biggest first, less the island's parts beside it, gives pieces of land; one within PARTED_M
        of the island is bigger land if it is in a bigger island, or if it has no island and is MAINLAND_KM2 or
        more, or has that much round the gap (_mainland_at). Rocks of under a hectare are passed over."""
        import shapely

        isl = self.feature(identifier)
        if isl is None or isl.layer != "islands" or isl.record.get("type") != "unnamed island":
            return False
        own_km2 = float(isl.record.get("area_km2") or 0.0)
        west, south, east, north = isl.record["bbox"]
        k = math.cos(math.radians((south + north) / 2))
        scale = np.array([k * M_PER_DEG_LAT_MIN, M_PER_DEG_LAT_MIN])

        def flat(g):   # metres, near enough for a gap of tens of metres
            return shapely.transform(g, lambda c: c * scale)

        countries = [a for a in (self.feature(i) for i in self.relationships(identifier).get("in", ()))
                     if a is not None and a.layer == "countries"]
        slack = PARTED_M / (M_PER_DEG_LAT_MIN * max(k, 1e-3))   # PARTED_M or more, in degrees
        for box in _grown_boxes(isl.record["bbox"], PARTED_M):
            own = [g for g in (shapely.clip_by_rect(q, *box) for q in self._parts(isl, [box])) if not g.is_empty]
            if not own:
                continue
            tree = shapely.STRtree(own)
            parts = []
            for country in countries:
                for part, tbox in self._pieces_with_tiles(country, [box]):
                    part = shapely.clip_by_rect(part, *box)
                    if not part.is_empty:
                        parts.append((part, tbox))
            parts.sort(key=lambda t: -t[0].area)   # the biggest first: the mainland, if it is there
            for part, tbox in parts:
                w, s, e, n = part.bounds
                beside = tree.query(shapely.box(w - slack, s - slack, e + slack, n + slack)).tolist()
                if not beside:
                    continue
                rest = part
                for j in beside:
                    rest = shapely.difference(rest, own[j])
                edge = shapely.box(max(tbox[0], box[0]), max(tbox[1], box[1]), min(tbox[2], box[2]),
                                   min(tbox[3], box[3])).exterior   # where the land may go on
                pieces = sorted((g for g in shapely.get_parts(rest) if not g.is_empty and g.area > 0),
                                key=lambda g: -g.area)
                for g in pieces:
                    m2 = g.area * scale[0] * scale[1]
                    reaches_edge = shapely.intersects(g, edge)
                    if m2 < 1e4 and not reaches_edge:
                        continue   # a rock of under a hectare
                    near = [own[j] for j in beside if shapely.dwithin(own[j], g, slack)]
                    if not near or min(shapely.distance(flat(q), flat(g)) for q in near) > PARTED_M:
                        continue
                    p = shapely.point_on_surface(g)
                    there = [a for a in self.at(p.y, p.x, layers=["islands"]) if a.id != identifier]
                    if there:
                        if max(float(a.record.get("area_km2") or 0.0) for a in there) > own_km2:
                            return True
                    elif m2 >= MAINLAND_KM2 * 1e6 or (reaches_edge and self._mainland_at(
                            countries, isl, shapely.shortest_line(shapely.union_all(near), g).coords[-1], flat)):
                        return True
        return False

    def _mainland_at(self, countries: list, isl: Area, q, flat) -> bool:
        """Whether the land at q, a point on its edge, has MAINLAND_KM2 or more within MAINLAND_M, the island
        left out."""
        import shapely

        at = shapely.Point(q)
        for box in _grown_boxes([q[0], q[1], q[0], q[1]], MAINLAND_M):
            own = self._land_in(isl, box)
            for country in countries:
                land = shapely.difference(self._land_in(country, box), own)
                if any(not w.is_empty and shapely.distance(w, at) < 1e-5 and shapely.area(flat(w)) >= MAINLAND_KM2 * 1e6
                       for w in shapely.get_parts(land)):
                    return True
        return False

    def _land_in(self, area: Area, box):
        """A feature's land within a box (west, south, east, north, not across the 180 degree line), as one
        shape: each part cut to the box before they are joined, as a country's parts can be large."""
        import shapely

        parts = [shapely.clip_by_rect(g, *box) for g in self._parts(area, [box])]
        return shapely.union_all([g for g in parts if not g.is_empty])

    def _distance_to(self, p: int, holder: Area, area: Area, metres: float, touching: set, near_km: dict,
                     point_layer: bool, reach) -> float | None:
        """How far a feature is from the holder, or None when beyond `metres`: 0 for one the stored
        relationships put in, across or beside it; else measured from the pack tiles near both."""
        if area.id in touching:
            return 0.0
        rel = self.relationships(area.id)
        if holder.id in rel.get("in", ()) or holder.id in rel.get("same", ()) or holder.id in rel.get("crosses", ()) \
                or any(x[0] == holder.id for x in (*rel.get("partly", ()), *rel.get("overlaps", ()))):
            return 0.0
        if area.id in near_km:   # an area of the holder's own layer that nearly touches it, measured in the build
            return near_km[area.id] * 1000.0
        if point_layer:
            best = None
            for lon, lat in self._points_of(area, reach):
                found = self._nearest(holder.pack, holder, Flat(lat, lon), lat, lon,
                                      float(self._box_distance_m(np.asarray([holder.record["bbox"]], dtype=np.float64),
                                                                 lat, lon)[0]), metres)
                if found is not None and (best is None or found.distance_m < best):
                    best = found.distance_m
            return best
        return self._shapes_apart(p, holder, area, metres)

    def _points_of(self, area: Area, reach) -> list[tuple[float, float]]:
        """A point feature's points (lon, lat) within reach: its own point, or each of its points in the pack
        tiles there, for a feature of several points."""
        import shapely

        found = []
        for kind_data in self._parts(area, reach):
            found += [tuple(c) for c in shapely.get_coordinates(kind_data).tolist()]
        if not found and area.record.get("point"):
            found = [tuple(area.record["point"])]
        return found

    def outline(self, area: Area, tolerance_m: float | None = None, within=None) -> tuple[list, float]:
        """An area's whole outline, for shape mode (P6-T25): its shapes in longitude and latitude, as the pack tiles
        cut them (join them to measure them), and the tolerance they were simplified to, 0 for the exact shapes.
        With tolerance_m, the coarsest drawing level that holds the area and whose tolerance is at most that is read,
        which for a large country is far fewer points; else, or when none fits, the exact pack tiles. With within,
        a box (west, south, east, north, possibly across the 180 degree line), only the tiles meeting it are read,
        as shape mode's scan does for the view at a small scale (P6-T32)."""
        record = area.record
        own = record.get("bbox")
        if own is None:
            return [], 0.0
        boxes = None
        if within is not None:
            boxes = [b for w, e in _intervals(within[0], within[2])
                     for b in _meet_boxes((w, within[1], e, within[3]), own)]
            if not boxes:
                return [], 0.0
        if tolerance_m is not None:
            levels = sorted(self._indexes[area.pack].pack.drawing_levels.values(),
                            key=lambda d: -d.get("tolerance_m", 0.0))
            for draw in levels:
                if draw.get("tolerance_m", 0.0) > tolerance_m or ("layers" in draw and area.layer not in draw["layers"]) \
                        or record.get("area_km2", 0.0) < draw.get("min_km2", 0):
                    continue
                shapes = self._drawn_parts(area, draw, boxes)
                if shapes:
                    return shapes, float(draw.get("tolerance_m", 0.0))
        whole = boxes if boxes is not None else [(w, own[1], e, own[3]) for w, e in _intervals(own[0], own[2])]
        return self._parts(area, whole), 0.0

    def _drawn_parts(self, area: Area, draw: dict, boxes=None) -> list:
        """An area's shapes from one drawing level's tiles over its box, or over the boxes given (outline)."""
        index = self._indexes[area.pack]
        level = draw["tile_level"]
        own = area.record["bbox"]
        if boxes is None:
            boxes = [(w, own[1], e, own[3]) for w, e in _intervals(own[0], own[2])]
        out, seen = [], set()
        for west, south, east, north in boxes:
            x0, y0 = tiles.tile_of(west, south, level)
            x1, y1 = tiles.tile_of(east, north, level)
            for x, y in index.tiles_in("draw", draw["id"], x0, x1, y0, y1):
                if (x, y) in seen:
                    continue
                seen.add((x, y))
                data = self._tile(area.pack, "draw", draw["id"], x, y)
                entries = list(data.by_feature.get(area.number, ()))
                if entries:
                    with self._shapes:
                        geoms = data.shapes_of(entries, tiles.tile_box(level, x, y))
                    out.extend(geoms[i] for i in entries)
        return out

    def _parts(self, area: Area, boxes) -> list:
        """The shapes of a feature's parts, in longitude and latitude, from its pack tiles meeting the boxes
        (west, south, east, north, none across the 180 degree line). A pack tile it wholly covers is the tile's
        own box."""
        import shapely

        index = self._indexes[area.pack]
        own = area.record["bbox"]
        out = []
        seen = set()
        for box in boxes:
            for w, s, e, n in [b for b in _meet_boxes(box, own)]:
                for level in index.pack.tile_levels:
                    x0, y0 = tiles.tile_of(w, s, level)
                    x1, y1 = tiles.tile_of(e, n, level)
                    for x, y in index.tiles_in("tile", level, x0, x1, y0, y1):
                        if (level, x, y) in seen:
                            continue
                        seen.add((level, x, y))
                        data = self._tile(area.pack, "tile", level, x, y)
                        for i in data.by_feature.get(area.number, ()):
                            if data.entries.kinds[i] == tiles.COVERED:
                                out.append(shapely.box(*tiles.tile_box(level, x, y)))
                            else:
                                with self._shapes:
                                    out.append(data.shape(i))
        return out

    def in_window(self, near: Near, window) -> bool:
        """Whether a feature has some part in the map window (render.window.Window, P4-T17az, NAV-13, DP230), from
        Near, its nearest point to the centre: cheapest first, that point nearer than the window's nearest edge, or
        in the window; else its bounding box against the window's reach; else its shapes there, projected."""
        if near.distance_m <= window.inner_m or window.contains(near.lat, near.lon):
            return True
        bbox = near.area.record.get("bbox")
        if bbox is None or (bbox[0] == bbox[2] and bbox[1] == bbox[3]) or not window.box_may_meet(bbox):
            return False   # a place of one point is in the window only if that point is
        return window.meets(self._window_parts(near.area, window))

    def _window_parts(self, area: Area, window) -> list:
        """The shapes of a feature's parts in the window's reach, for in_window: from the coarsest drawing level that
        holds it and is finer than a thousandth of the window's reach, about a pixel, as the map draws it, else from
        the exact pack tiles, as _parts. With England's pack open, the exact tiles of a wide window hold every street."""
        index = self._indexes[area.pack]
        fits = [d for d in index.pack.drawing_levels.values()
                if d.get("tolerance_m", math.inf) * 1000 <= window.reach_m
                and area.layer in d.get("layers", (area.layer,))
                and (not area.area_km2 or area.area_km2 >= d.get("min_km2", 0))]
        if not fits:
            return self._parts(area, window.boxes)
        import shapely

        draw = max(fits, key=lambda d: d.get("tolerance_m", 0.0))
        level, out = draw["tile_level"], []
        for box in window.boxes:
            for w, s, e, n in _meet_boxes(box, area.record["bbox"]):
                x0, y0 = tiles.tile_of(w, s, level)
                x1, y1 = tiles.tile_of(e, n, level)
                for x, y in index.tiles_in("draw", draw["id"], x0, x1, y0, y1):
                    data = self._tile(area.pack, "draw", draw["id"], x, y)
                    for i in data.by_feature.get(area.number, ()):
                        if data.entries.kinds[i] == tiles.COVERED:
                            out.append(shapely.box(*tiles.tile_box(level, x, y)))
                        else:
                            with self._shapes:
                                out.append(data.shape(i))
        return out   # a part the drawing level leaves out is smaller than a pixel

    def _pieces_with_tiles(self, area: Area, boxes) -> list[tuple]:
        """Like _parts, each with the box of its pack tile: [(shape, tile box)]."""
        import shapely

        index = self._indexes[area.pack]
        out, seen = [], set()
        for box in boxes:
            for w, s, e, n in _meet_boxes(box, area.record["bbox"]):
                for level in index.pack.tile_levels:
                    x0, y0 = tiles.tile_of(w, s, level)
                    x1, y1 = tiles.tile_of(e, n, level)
                    for x, y in index.tiles_in("tile", level, x0, x1, y0, y1):
                        if (level, x, y) in seen:
                            continue
                        seen.add((level, x, y))
                        data = self._tile(area.pack, "tile", level, x, y)
                        tbox = tiles.tile_box(level, x, y)
                        for i in data.by_feature.get(area.number, ()):
                            if data.entries.kinds[i] == tiles.COVERED:
                                out.append((shapely.box(*tbox), tbox))
                            else:
                                with self._shapes:
                                    out.append((data.shape(i), tbox))
        return out

    def shared_border(self, a: Area, b: Area) -> list:
        """The border two areas share, as lines in longitude and latitude, each stretch whole (P3-T24f, DP201):
        a stretch with two ends, or a closed ring with none, as round an enclave. Only the pack tiles where both
        have shapes are read, and the cuts along pack tile edges are left out.

        Both shapes are read from one pack (P4-T17h): each pack simplifies a layer as one coverage, so there two
        neighbours' outlines meet exactly, but a 10 metre outline of one pack and a 100 metre outline of another
        only touch at the points they keep alike, which left England and Wales about 30 crumbs of border, each a
        few hundred metres. A pack holding both whole comes first, the most detailed of those, as a partial record
        may be cut short at its pack's edge; then any pack holding both; else each from its own pack."""
        for p, (na, ra), (nb, rb) in self._packs_holding_both(a, b):
            found = self._shared_border_of(Area(p, na, ra, self.naming), Area(p, nb, rb, self.naming))
            if found:
                return found
        return self._shared_border_of(a, b)

    def border_stretches(self, a: Area, b: Area) -> list:
        """The border two areas share as Bordering says it (P3-T32c, P4-T17h): its parts joined where their ends
        meet; then the parts either side of a break joined across it, when they are under WATER_GAP_M apart and
        no third area of their layer is round either end or on the way between: where the border leaves the land
        and rejoins it, as across the tidal Tweed at Berwick or the Dee's marshes, or a break in the map's shapes.
        So each neighbour has one border with two ends, unless a third area, such as Andorra between France and
        Spain, parts it. A crumb under JOIN_M long beside a longer stretch, such as a spike where a pack tile's edge
        cut the shapes, is a slip of the shapes and left out."""
        import shapely

        lines = join_parts(self.shared_border(a, b))
        if len(lines) > 1:
            lines = join_parts(lines, WATER_GAP_M, may_join=self._nothing_else_between(a, b, lines))
        lengths = [float(_ends_apart_m(c[:-1], c[1:]).sum()) for c in (shapely.get_coordinates(g) for g in lines)]
        if any(m >= JOIN_M for m in lengths):
            lines = [g for g, m in zip(lines, lengths) if m >= JOIN_M]
        return lines

    def _nothing_else_between(self, a: Area, b: Area, lines: list):
        """may_join for border_stretches: whether two ends (lon, lat) of parts of a and b's border have no third
        area of their layer within END_PROBE_M of either, as where three borders meet, or on the straight way
        between. The layer covers the land, so what is left between is water, or a and b themselves. The third
        areas are a's and b's other neighbours, read once for all the ends, in metres round the border's middle."""
        import shapely

        west, south, east, north = shapely.bounds(shapely.union_all(lines)).tolist()
        reach = _grown_boxes((west, south, east, north), WATER_GAP_M + END_PROBE_M)
        others = {i for r in (self.relationships(a.id), self.relationships(b.id))
                  for k in ("next", "near") for i, _km in r.get(k, ())} - {a.id, b.id}
        shapes = []
        for identifier in sorted(others):
            other = self.feature(identifier)
            if other is not None and other.layer == a.layer and any(_meet_boxes(r, other.record["bbox"]) for r in reach):
                shapes.extend(self._parts(other, reach))
        if not shapes:
            return lambda p, q: True
        flat = Flat((south + north) / 2.0, (west + east) / 2.0)
        tree = shapely.STRtree([flat.transform(g) for g in shapes])
        near_end = {}

        def at(p) -> np.ndarray:
            x, y = flat.forward(float(p[1]), float(p[0]))
            return np.array([float(x), float(y)])

        def end_clear(p) -> bool:
            key = (float(p[0]), float(p[1]))
            if key not in near_end:
                near_end[key] = not len(tree.query(shapely.Point(at(p)), predicate="dwithin", distance=END_PROBE_M))
            return near_end[key]

        def may_join(p, q) -> bool:
            return end_clear(p) and end_clear(q) and not len(
                tree.query(shapely.LineString([at(p), at(q)]), predicate="intersects"))
        return may_join

    def _packs_holding_both(self, a: Area, b: Area) -> list[tuple]:
        """The packs holding both areas, as (pack, (number, record) of a, (number, record) of b): those holding
        both whole first, then the rest, each in the order of _holding, the most detailed first."""
        theirs = dict(self._holding(b.id, b.layer))
        both = []
        for p, na in self._holding(a.id, a.layer):
            if p not in theirs:
                continue
            try:
                ra, rb = self._indexes[p].pack.feature(na), self._indexes[p].pack.feature(theirs[p])
            except DamagedRecord as exc:
                self._note(exc)
                continue
            both.append((p, (na, ra), (theirs[p], rb)))
        return sorted(both, key=lambda t: bool(t[1][1].get("partial") or t[2][1].get("partial")))

    def _shared_border_of(self, a: Area, b: Area) -> list:
        """The border two areas share, from the pack tiles each area's own pack holds (see shared_border)."""
        import shapely

        boxes_a = _grown_boxes(b.record["bbox"], 1000.0)
        boxes_b = _grown_boxes(a.record["bbox"], 1000.0)
        mine = self._pieces_with_tiles(a, boxes_a)
        theirs = self._pieces_with_tiles(b, boxes_b)
        if not mine or not theirs:
            return []
        # Only the pieces whose tiles meet a tile of the other: the border is there.
        tiles_b = shapely.STRtree([shapely.box(*t) for _g, t in theirs])
        tiles_a = shapely.STRtree([shapely.box(*t) for _g, t in mine])
        mine = [m for m in mine if len(tiles_b.query(shapely.box(*m[1]), predicate="intersects"))]
        theirs = [t for t in theirs if len(tiles_a.query(shapely.box(*t[1]), predicate="intersects"))]
        if not mine or not theirs:
            return []
        ua = _union([g for g, _t in mine])
        ub = _union([g for g, _t in theirs])
        shared = shapely.intersection(shapely.boundary(ua), shapely.boundary(ub))
        # The edges of the pack tiles read are cuts, not borders.
        frame = shapely.union_all([shapely.boundary(shapely.union_all([shapely.box(*t) for _g, t in mine])),
                                   shapely.boundary(shapely.union_all([shapely.box(*t) for _g, t in theirs]))])
        shared = shapely.difference(shared, shapely.buffer(frame, 1e-9))
        lines = [g for g in shapely.get_parts(shared) if shapely.get_type_id(g) in (1, 2, 5)]
        if not lines:
            return []
        merged = shapely.line_merge(shapely.union_all(lines))
        return [g for g in shapely.get_parts(merged) if shapely.length(g) > 0]

    def _shapes_apart(self, p: int, holder: Area, area: Area, metres: float) -> float | None:
        """The least distance between two features' shapes, from the pack tiles where each comes within reach of
        the other: the nearest points are found in a flat view round the middle of that ground, then measured on
        the ellipsoid. None when either has no shape there."""
        import shapely

        theirs = self._parts(area, _grown_boxes(holder.record["bbox"], metres))
        if not theirs:
            return None
        mine = self._parts(holder, _grown_boxes(area.record["bbox"], metres))
        if not mine:
            return None
        a, b = shapely.union_all(theirs), shapely.union_all(mine)
        if a.intersects(b):
            return 0.0
        west, south, east, north = shapely.union_all([a, b]).bounds
        flat = Flat((south + north) / 2.0, (west + east) / 2.0)
        line = shapely.shortest_line(flat.transform(a), flat.transform(b))
        (x1, y1), (x2, y2) = shapely.get_coordinates(line).tolist()
        lat1, lon1 = (float(v) for v in flat.inverse(x1, y1))
        lat2, lon2 = (float(v) for v in flat.inverse(x2, y2))
        return geodesy.inverse(lat1, lon1, lat2, lon2)[0]

    def _inside(self, ranked: list[Found], identifier: str, limit: int) -> list[Found]:
        """The results that are the feature, or inside it, partly inside or crossing it, by the stored
        relationships, in their order, at most limit. Each result's point is first tested against the
        feature's box, so the relationships of most are never read."""
        holder = self.feature(identifier)
        if holder is None:
            return []
        box = holder.record.get("bbox")
        out = []
        for f in ranked:
            if len(out) >= limit:
                break
            if f.id == identifier:
                out.append(f)
                continue
            if box is not None and f.lat is not None and not _in_box(f.lat, f.lon, box):
                # A line or an area may reach into the box with its point outside it.
                if f.layer and self._geometry_of(f.layer) == "point":
                    continue
            # By the rule of Browse, so an island is found in the sea round it too (P3-T32g).
            if identifier in contents.holders(self.relationships(f.id), f.layer):
                out.append(f)
        return out

    def _geometry_of(self, layer: str) -> str:
        for index in self._indexes:
            for d in index.pack.layers:
                if d.get("id") == layer:
                    return d.get("geometry", "area")
        return "area"

    @staticmethod
    def _rows_within(boxes: np.ndarray, lat: float, radius_m: float) -> np.ndarray:
        """The rows of the boxes that may be within radius_m of latitude lat, in order: the only ones Nearby
        measures and sorts (P4-T3g). Measuring and sorting every one of England's 6.3 million features took about
        4 seconds in the browser, at every step. A box whose latitudes alone are further away is further than
        _box_distance_m's bound, so the boxes left out are those Nearby would never reach. Nearby asks the pack's
        index instead (_PackIndex.rows_within), which gives the same rows without reading every box; this is the
        rule it is tested against."""
        return Store._rows_within_reach(boxes, lat, Store._lat_reach_deg(radius_m))

    @staticmethod
    def _rows_within_reach(boxes: np.ndarray, lat: float, reach: float) -> np.ndarray:
        return np.flatnonzero((boxes[:, 1] <= lat + reach) & (boxes[:, 3] >= lat - reach))

    @staticmethod
    def _lat_reach_deg(radius_m: float) -> float:
        """radius_m as degrees of latitude, a little over, for _rows_within."""
        return (radius_m * (1 + 1e-9) + 1.0) / M_PER_DEG_LAT_MIN

    @staticmethod
    def _box_distance_m(boxes: np.ndarray, lat: float, lon: float) -> np.ndarray:
        """About how far each box is from the point: the least it can be, to
        within a few percent. Used to choose which areas to look at, and in
        what order."""
        west, south, east, north = boxes[:, 0], boxes[:, 1], boxes[:, 2], boxes[:, 3]
        dlat = np.maximum(np.maximum(south - lat, lat - north), 0.0)
        crosses = west > east
        inside = np.where(crosses, (lon >= west) | (lon <= east), (lon >= west) & (lon <= east))
        gap = np.minimum((west - lon) % 360.0, (lon - east) % 360.0)
        gap = np.where(inside, 0.0, np.minimum(gap, 180.0))
        near_lat = np.clip(lat, south, north)
        east_west = gap * 111_320.0 * np.cos(np.radians(near_lat)) * 0.9
        return np.hypot(dlat * M_PER_DEG_LAT_MIN, east_west)

    def _search_box(self, lat: float, lon: float, r: float, bbox) -> list[tuple[float, float, float, float]]:
        """The boxes (west, south, east, north), not crossing the 180 degree
        line, where tiles are looked at: a box round the point of half-width r
        metres, meeting the area's own box."""
        dlat = r / M_PER_DEG_LAT_MIN
        south, north = max(-90.0, lat - dlat), min(90.0, lat + dlat)
        worst = math.cos(math.radians(min(89.9, max(abs(south), abs(north)))))
        dlon = math.degrees(r / (geodesy.A_M * worst)) if worst > 1e-6 else 360.0
        if dlon >= 180.0 or max(abs(south), abs(north)) >= 89.0:
            spans = [(-180.0, 180.0)]
        else:
            spans = _intervals(geodesy.wrap_lon(lon - dlon), geodesy.wrap_lon(lon + dlon))
        w, s, e, n = bbox
        both = _meet(spans, _intervals(w, e))
        s, n = max(s, south), min(n, north)
        if s > n:
            return []
        return [(sw, s, se, n) for sw, se in both]

    def measure(self, area: Area, lat: float, lon: float, border: bool = False) -> Near | None:
        """The nearest point of one feature to the point, measured on the ellipsoid (INF-3, INF-8). With
        border, an area the point is inside gives its nearest point on the area's own boundary, not
        distance 0 (INF-3). A feature in no tile near it gives None."""
        lon = geodesy.wrap_lon(lon)
        flat = Flat(lat, lon)
        p = area.pack
        numbers, boxes = self._indexes[p].boxes
        where = np.nonzero(numbers == area.number)[0]
        if not len(where):
            return None
        lower = float(self._box_distance_m(boxes[where[:1]], lat, lon)[0])
        return self._nearest(p, area, flat, lat, lon, lower, geodesy.A_M * math.pi, border)

    def nearest_many(self, areas, lat: float, lon: float, radius_m: float) -> dict[str, Near]:
        """The nearest point of each of many features to the point, measured on the ellipsoid, for those within
        radius_m of it, by identifier: what Contains lists and how far each is (P3-T29c, INF-4). The answers are
        Store.measure's, found four ways, cheapest first:

        * a place of one point: its point, all measured together (geodesy.inverse_many);
        * an area you are in: distance 0, by the exact test "where am I" uses (Store.at);
        * a line, or an area you are not in, from a drawing level's tiles within radius_m, each tile read once for
          all the features measured from it: the nearest point of each part is found together in an azimuthal
          equidistant view round the point (whose distances from its centre are true on the sphere), the nearest
          part of each feature kept, and measured on the ellipsoid. The level is the coarsest that holds the
          feature whose tolerance is at most DRAWN_SHARE of the least distance its box allows, or of VIEW_SHARE of
          radius_m, whichever is more; beyond NEAR_EXACT_M, else the finest, as _search does. So for Contains
          Europe at 2,500 kilometres, a road 1,000 kilometres away is measured on the map's own 1,000 kilometre
          drawing, within 8 kilometres, and one nearby on the 150 kilometre drawing, within 1.5 kilometres;
        * any other, such as a road near you at 500 kilometres zoom, or an area smaller than every level keeps:
          from the exact pack tiles, one at a time, by _nearest, as Nearby measures it.

        A feature with no part within radius_m is left out, however near its box comes."""
        lon = geodesy.wrap_lon(lon)
        out: dict[str, Near] = {}
        areas = [a for a in areas if a.record.get("bbox") is not None]
        if not areas:
            return out
        boxes = np.array([a.record["bbox"] for a in areas], dtype=np.float64).reshape(-1, 4)
        lower = self._box_distance_m(boxes, lat, lon)
        single_point = (boxes[:, 0] == boxes[:, 2]) & (boxes[:, 1] == boxes[:, 3])
        geometry: dict[str, str] = {}
        levels: dict[int, list] = {}
        here = None
        points, exact, drawn = [], [], {}
        for k, a in enumerate(areas):
            if lower[k] > radius_m:
                continue
            if single_point[k]:
                points.append(k)
                continue
            if a.layer not in geometry:
                geometry[a.layer] = self._geometry_of(a.layer)
            is_area = geometry[a.layer] == "area"
            if is_area and lower[k] == 0.0:
                if here is None:
                    here = {f.id for f in self.at(lat, lon)}
                if a.id in here:
                    out[a.id] = Near(a, 0.0, 0.0, lat, lon, True)
                    continue
            if a.pack not in levels:   # coarsest first
                levels[a.pack] = sorted(self._indexes[a.pack].pack.drawing_levels.values(),
                                        key=lambda d: -d.get("tolerance_m", 0.0))
            allowed = DRAWN_SHARE * max(float(lower[k]), VIEW_SHARE * radius_m)
            fits = [d for d in levels[a.pack] if ("layers" not in d or a.layer in d["layers"])
                    and (not is_area or a.area_km2 >= d.get("min_km2", 0))]
            draw = next((d for d in fits if d.get("tolerance_m", 0.0) <= allowed), None)
            if draw is None and lower[k] > NEAR_EXACT_M and fits:
                draw = fits[-1]
            if draw is not None:
                drawn.setdefault((a.pack, draw["id"]), (draw, {}))[1][a.number] = a
            else:
                exact.append(k)
        if points:
            rows = np.array(points, dtype=np.intp)
            dist, bear = geodesy.inverse_many(lat, lon, boxes[rows, 1], boxes[rows, 0])
            for k, d, b in zip(points, dist.tolist(), bear.tolist()):
                if d <= radius_m:
                    out[areas[k].id] = Near(areas[k], d, 0.0 if d == 0.0 else b, float(boxes[k, 1]),
                                            float(boxes[k, 0]), d == 0.0)
        row = {a.id: k for k, a in enumerate(areas)}
        for (p, _ident), (draw, wanted) in drawn.items():
            for identifier, near in self._nearest_drawn(p, draw, wanted, lat, lon, radius_m).items():
                if near.distance_m == 0.0 and geometry[near.area.layer] == "area":
                    exact.append(row[identifier])   # a drawn outline round you, of an area you are not in
                else:
                    out[identifier] = near
        flat = Flat(lat, lon)
        for k in exact:
            found = self._nearest(areas[k].pack, areas[k], flat, lat, lon, float(lower[k]), radius_m)
            if found is not None:
                out[found.area.id] = found
        return out

    def _nearest_drawn(self, p: int, draw: dict, wanted: dict, lat: float, lon: float,
                       radius_m: float) -> dict[str, Near]:
        """nearest_many's third way: the features by number, from one drawing level's tiles."""
        import shapely

        index = self._indexes[p]
        level = draw["tile_level"]
        boxes = np.array([a.record["bbox"] for a in wanted.values()], dtype=np.float64).reshape(-1, 4)
        shapes, owners = [], []
        seen = set()
        for west, south, east, north in self._search_box(lat, lon, radius_m, (-180.0, -90.0, 180.0, 90.0)):
            x0, y0 = tiles.tile_of(west, south, level)
            x1, y1 = tiles.tile_of(east, north, level)
            for x, y in index.tiles_in("draw", draw["id"], x0, x1, y0, y1):
                if (x, y) in seen:
                    continue
                seen.add((x, y))
                if not _boxes_reach(boxes, [tiles.tile_box(level, x, y)]).any():
                    continue   # none of the features is there: the tile is not read
                data = self._tile(p, "draw", draw["id"], x, y)
                # Whichever is fewer is gone through: a tile may hold thousands of roads.
                here = data.by_feature.present(wanted)
                if not here:
                    continue
                entries, of = data.by_feature.entries_for(here)
                entries = entries.tolist()
                geoms = data.shapes_of(entries, tiles.tile_box(level, x, y))
                shapes.extend(geoms[i] for i in entries)
                owners.extend(of.tolist())
        if not shapes:
            return {}
        view = Flat(lat, lon, azimuthal=True)
        projected = view.transform(np.array(shapes, dtype=object))
        origin = shapely.Point(0.0, 0.0)
        gap = np.nan_to_num(shapely.distance(origin, projected), nan=np.inf)
        owners = np.array(owners, dtype=np.intp)
        order = np.lexsort((gap, owners))
        _numbers, first = np.unique(owners[order], return_index=True)
        best = order[first]
        best = best[np.isfinite(gap[best])]
        if not len(best):
            return {}
        ends = shapely.get_coordinates(shapely.shortest_line(origin, projected[best]))[1::2]
        n_lat, n_lon = (np.asarray(v, dtype=np.float64) for v in view.inverse(ends[:, 0], ends[:, 1]))
        dist, bear = geodesy.inverse_many(lat, lon, n_lat, n_lon)
        out = {}
        for b, d, bearing, a_lat, a_lon in zip(owners[best].tolist(), dist.tolist(), bear.tolist(), n_lat.tolist(),
                                               n_lon.tolist()):
            if d <= radius_m:
                area = wanted[b]
                out[area.id] = Near(area, d, bearing, a_lat, a_lon, False)
        return out

    def _nearest(self, p: int, area: Area, flat: Flat, lat: float, lon: float,
                 lower: float, radius_m: float, border: bool = False, coarse: bool = False) -> Near | None:
        """coarse lets a wide Nearby measure on the drawing shapes (see _search, P4-T3h)."""
        r = max(lower * 1.25, FIRST_SEARCH_M)
        while True:
            r = min(r, radius_m)
            best = self._search(p, area, flat, lat, lon, r, lower, border, radius_m if coarse else 0.0)
            if best is not None and best[0] <= r:
                break
            if r >= radius_m:
                return None
            r *= SEARCH_GROWTH
        _, x, y, on_border = best
        inside = best[0] == 0.0 or on_border
        if best[0] == 0.0:
            n_lat, n_lon = lat, lon
        else:
            n_lat, n_lon = (float(v) for v in flat.inverse(x, y))
        distance, bearing, _arrival = geodesy.inverse(lat, lon, n_lat, n_lon)
        if distance > radius_m:
            return None
        return Near(area, distance, 0.0 if best[0] == 0.0 else bearing, n_lat, n_lon, inside)

    def _search(self, p: int, area: Area, flat: Flat, lat: float, lon: float, r: float, lower: float,
                border: bool = False, coarse_m: float = 0.0):
        """The nearest point of the area's shapes in tiles within r metres:
        (distance in the flat view, x, y), or None if there is none. coarse_m, when not 0, is a wide Nearby's
        radius: from NEAR_COARSE_M on, the finest drawing shapes are used when they are within a two-thousandth
        of it (25 metres at 50 km), as distances are said to about a hundred metres at that zoom. With England's
        pack open, Nearby at 100 km read 2,172 pack tiles, every street in them, about 4 seconds (P4-T3h)."""
        import shapely

        index = self._indexes[p]
        draw = index.finest_drawing
        coarse = (draw is not None and coarse_m >= NEAR_COARSE_M and draw.get("tolerance_m", math.inf) * 2000 <= coarse_m
                  and area.layer in draw.get("layers", (area.layer,)))
        # A line has no area, so it passes the drawing's least area only on a wide Nearby, where the drawing level
        # holds its layer: England's one "Unnamed railway line" took 2 of Nearby's 3 seconds at 100 km.
        if draw is not None and (lower > NEAR_EXACT_M or coarse) and (
                area.area_km2 >= draw.get("min_km2", 0) or (coarse and not area.area_km2)):
            kinds = [("draw", draw["id"], draw["tile_level"])]
        else:
            kinds = [("tile", level, level) for level in index.pack.tile_levels]
        origin = shapely.Point(0.0, 0.0)
        parts = []   # (data, entry, where, box)
        for west, south, east, north in self._search_box(lat, lon, r, area.record["bbox"]):
            for kind, ident, level in kinds:
                x0, y0 = tiles.tile_of(west, south, level)
                x1, y1 = tiles.tile_of(east, north, level)
                for x, y in index.tiles_in(kind, ident, x0, x1, y0, y1):
                    data = self._tile(p, kind, ident, x, y)
                    for i in data.by_feature.get(area.number, ()):
                        parts.append((data, i, (x, y, level)))
        if not parts:
            return None
        # Each part's box first, nearest first: a part whose box is further than the best point found so far
        # cannot hold a nearer one, so it is never put into the flat view, which was most of the time Nearby
        # took at wide zooms, refilled after every move (17 November 2026). The bound and the flat view each
        # differ from the true distance by a few percent, so a part is skipped only with a tenth to spare.
        boxes = np.array([self._part_box(data, i, where) for data, i, where in parts], dtype=np.float64)
        bound = self._box_distance_m(boxes, lat, lon)
        best = None
        for k in np.argsort(bound, kind="stable").tolist():
            if best is not None and bound[k] > best[0] * PART_SKIP_MARGIN:
                break
            data, i, where = parts[k]
            found = self._part_distance(data, i, where, flat, lat, lon, origin, border)
            if found is not None and (best is None or found[0] < best[0]):
                best = found
        return best

    def _part_box(self, data: TileData, i: int, where) -> tuple[float, float, float, float]:
        """A part's box (west, south, east, north): the pack tile's for a covered note, else its shape's."""
        import shapely

        if data.entries.kinds[i] == tiles.COVERED:
            x, y, level = where
            return tiles.tile_box(level, x, y)
        with self._shapes:
            shape = data.shape(i)
        return tuple(shapely.bounds(shape).tolist())

    def _part_distance(self, data: TileData, i: int, where, flat: Flat, lat: float, lon: float, origin,
                       border: bool = False):
        import shapely

        x, y, level = where
        entry = data.entries[i]
        if entry.kind == tiles.COVERED:
            if border:   # a tile wholly inside the area has no border in it
                return None
            west, south, east, north = tiles.tile_box(level, x, y)
            n_lat = min(max(lat, south), north)
            if west <= lon <= east:
                n_lon = lon
            else:
                n_lon = west if ((west - lon) % 360.0) <= ((lon - east) % 360.0) else east
            px, py = (float(v) for v in flat.forward(n_lat, n_lon))
            return math.hypot(px, py), px, py, False
        with self._shapes:
            shape = data.shape(i)
            inside = shapely.intersects_xy(shape, lon, lat)
        if inside and not border:
            return 0.0, 0.0, 0.0, False
        if border:   # the area's own boundary: not the cuts along the tile's edges
            import shapely.geometry as sg
            west, south, east, north = tiles.tile_box(level, x, y)
            cuts = sg.box(west, south, east, north).boundary.buffer(1e-6)
            shape = shapely.difference(shape.boundary, cuts)
            if shape.is_empty:
                return None
        projected = flat.transform(shape)
        distance = float(shapely.distance(origin, projected))
        line = shapely.shortest_line(origin, projected)
        x1, y1 = shapely.get_coordinates(line)[-1]
        return distance, float(x1), float(y1), bool(border and inside)
