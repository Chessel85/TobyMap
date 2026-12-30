"""A line in shape mode (P6-T96; TCH-5): a road, a railway or a river, such as the M3.

A line as read is many lines: the two carriageways of a motorway, a river's side channels, a railway's branches, and
gaps where a road shares its way with another. The raster scan and Roaming hear all of it. A drive and a trace need
one way through it, the main route: the shortest way along the line between its two ends that are furthest apart.

route() finds it:

1. Every point of the line is a node, joined to the next along it. A loose end within SNAP_M of another point is joined
   to it, as a pack tile's cut can leave a gap of a metre or so.
2. Each bit still apart is joined to what is nearest one of its ends, the smallest gaps first. A metre of gap costs GAP_COST metres,
   so the route keeps to the line where it can.
3. From any node, the furthest along the line is one end, and the furthest from that is the other. A road or railway
   has carriageways or tracks side by side, which may meet at one end only, so the furthest apart would be out on one
   and back on the other: to find the ends, points within ABREAST_M of each other are joined.
4. The route between them may change carriageway too, but only where that saves CHANGE_SHARE of the way.
5. A ring, such as the M60, has a second way back between those ends, well apart from the first: then the main route is
   once round it. One broken by less than RING_BREAK of its length is still a ring; the M25, broken by the A282 at
   the Dartford Crossing, is not, and is said to be nearly one.

A river is followed the way it flows, as OpenStreetMap draws it. Any other line starts at its west end when it is wider
than it is tall, else at its north end; a ring starts at its top and goes clockwise.
"""
from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field

import numpy as np
import shapely

from mapcore.describe import say
from mapcore.describe import words as words_mod
from mapcore.geo import geodesy
from mapcore.shape import measures as M

SNAP_M = 10.0             # a loose end this near another point of the line is joined to it
GAP_COST = 3.0            # a metre across a gap counts as this many along the line
ABREAST_M = 80.0          # the carriageways of a road, or tracks of a railway, are this near each other
SPACING_M = 100.0         # points along a road or railway are no further apart than this, so carriageways have some abreast
SPACED_MOST = 40_000      # ... or about this many points in all, for the longest
CHANGE_SHARE, CHANGE_M = 0.02, 500.0   # what a change of carriageway costs: this share of the way, and at least this
GAP_SAID_M = 200.0        # a gap in the main route shorter than this is not told, as at a roundabout
APART_SHARE, APART_M = 1 / 30, 60.0   # a ring's second way is this far from the first: more than two carriageways are
RING_BREAK = 0.02         # a ring may be broken by this share of its length
NEARLY_RING = 0.15        # ends this near each other, as a share of the way between them, are nearly a ring
STRAIGHT, GENTLE, WINDING = 1.05, 1.2, 1.5   # the way against the straight line: up to each, and very winding above
THIN = 50.0               # over this many times as tall as wide, or as wide as tall, it is not said in times
RING_MOST = 1.5           # ... and no longer than this many times the first
FLOWING = ("river", "stream")   # the types followed the way they are drawn, which is the way they flow
WIDEST_DEG = 170.0        # a line reaching further round the globe, such as the equator, has no shape to show
ENDS_AT_ONCE = 50         # a bit's ends are measured against the rest of the line this many at a time
LEAST_SIDE = 0.25         # a line is scanned and traced in a box no thinner than this share of its longer side
STRETCH_POINTS = 32       # the line is cut into stretches of this many points, so the scan looks only at those near a cell


@dataclass
class Line:
    """What shape mode knows of a line beyond its shape: its main route, in the shape's projection."""
    route: np.ndarray = field(repr=False)
    ring: bool = False
    gaps: list = field(default_factory=list)   # the lengths of the gaps on the main route worth telling


def fits(record: dict) -> bool:
    """Whether a line's box is narrow enough to be shown as a shape."""
    box = record.get("bbox")
    if box is None:
        return False
    across = box[2] - box[0]
    return (across + 360.0 if across < 0 else across) <= WIDEST_DEG


def with_room(box) -> tuple[float, float, float, float]:
    """A line's box, (left, top, right, bottom), its shorter side made at least LEAST_SIDE of its longer, evenly either
    side of it, so that a nearly straight road is heard as one and its last few metres of bend are not stretched to the
    whole height of the sound."""
    x0, y0, x1, y1 = (float(v) for v in box)
    least = max(LEAST_SIDE * max(x1 - x0, y1 - y0), 1e-12)
    wide, high = max(least - (x1 - x0), 0.0) / 2.0, max(least - (y1 - y0), 0.0) / 2.0
    return x0 - wide, y0 - high, x1 + wide, y1 + high


def prepare(geoms, kind: str = "") -> M.Shape:
    """A line as read as a shape of one part, with its main route."""
    geoms = [g for g in geoms if g is not None and not g.is_empty]
    projection = M.Projection(*M.centre_of(geoms))
    pieces = shapely.get_parts(np.array([M._project(g, projection) for g in geoms], dtype=object)) if geoms else []
    pieces = [p for p in pieces if p.geom_type == "LineString" and p.length > 0]
    if not pieces:
        return M.Shape(projection, [])
    way, ring, gaps = route(pieces, kind in FLOWING)
    cut = []
    for p in pieces:
        xy = shapely.get_coordinates(p)
        cut.extend(shapely.LineString(xy[i:i + STRETCH_POINTS + 1]) for i in range(0, len(xy) - 1, STRETCH_POINTS))
    geom = shapely.multilinestrings(cut)
    middle = shapely.LineString(way).interpolate(0.5, normalized=True)
    lat, lon = projection.inverse(middle.x, middle.y)
    return M.Shape(projection, [M.Part(1, 0.0, lat, lon, geom)], line=Line(way, ring, gaps))


def route(pieces, flows: bool = False) -> tuple[np.ndarray, bool, list[float]]:
    """The main route through lines in metres: its points, whether it is a ring, and the gaps on it."""
    spacing = max(SPACING_M, sum(p.length for p in pieces) / SPACED_MOST)
    if not flows:
        pieces = shapely.segmentize(np.array(pieces, dtype=object), spacing)
    xy, near, drawn, abreast = _graph(pieces, 0.0 if flows else max(ABREAST_M, 0.75 * spacing))
    tied = _with(near, abreast, 0.0)
    first = _furthest(tied, 0)[0]
    last, before = _furthest(tied, first)
    if abreast:
        change = max(CHANGE_M, CHANGE_SHARE * _length(xy, _back(before, last)))
        last, before = _furthest(_with(near, abreast, change), first, last)
    there = _back(before, last)
    length = _length(xy, there)
    back = _other_way(xy, near, there, length)
    ring = back is not None
    path = there + back[1:] if ring else there
    if not ring and len(there) > 2 and math.dist(xy[first], xy[last]) <= RING_BREAK * length:
        ring, path = True, there + there[:1]
    if ring:
        path = _clockwise_from_top(xy, path)
    elif flows:
        with_it = sum(math.dist(xy[a], xy[b]) * (drawn.get((a, b), 0) - drawn.get((b, a), 0))
                      for a, b in zip(path, path[1:]))
        path = path[::-1] if with_it < 0 else path
    else:
        wide, tall = np.ptp(xy, axis=0)
        a, b = xy[path[0]], xy[path[-1]]
        if (a[0] > b[0]) if wide >= tall else (a[1] < b[1]):
            path = path[::-1]
    gaps = [math.dist(xy[a], xy[b]) for a, b in zip(path, path[1:]) if (a, b) not in drawn and (b, a) not in drawn]
    return xy[path], ring, [g for g in gaps if g >= GAP_SAID_M]


def _graph(pieces, reach: float):
    """The points, once each; each one's neighbours as (node, cost); the steps drawn, one way each; and the pairs of
    points abreast, within reach of each other, none when it is 0."""
    coords, which = shapely.get_coordinates(np.array(pieces, dtype=object), return_index=True)
    keys, node_of = np.unique(np.round(coords), axis=0, return_inverse=True)   # to the metre, as the join snaps
    node_of = np.asarray(node_of).ravel()
    xy = keys.astype(float)
    n = len(xy)
    near: list[list] = [[] for _ in range(n)]
    drawn: dict = {}
    parent = list(range(n))

    def top(k):
        while parent[k] != k:
            parent[k] = parent[parent[k]]
            k = parent[k]
        return k

    def join(a, b, cost):
        near[a].append((b, cost))
        near[b].append((a, cost))
        parent[top(a)] = top(b)

    same = which[1:] == which[:-1]
    for a, b in zip(node_of[:-1][same].tolist(), node_of[1:][same].tolist()):
        if a != b:
            if (a, b) not in drawn and (b, a) not in drawn:
                join(a, b, math.dist(xy[a], xy[b]))
            drawn[(a, b)] = 1
    points = shapely.points(xy)
    loose = np.array([k for k in range(n) if len({b for b, _c in near[k]}) == 1], dtype=np.intp)
    if len(loose):
        ends, others = shapely.STRtree(points).query(points[loose], predicate="dwithin", distance=SNAP_M)
        for a, b in zip(loose[ends].tolist(), others.tolist()):
            if a != b and all(b != c for c, _cost in near[a]):
                join(a, b, GAP_COST * math.dist(xy[a], xy[b]))
    abreast = _abreast(xy, near, reach) if reach else []
    for a, b, apart in sorted(abreast, key=lambda pair: pair[2]):
        if top(a) != top(b):
            join(a, b, GAP_COST * apart)
    while True:   # each bit still apart joined to the nearest of the rest, until all are one
        of = np.array([top(k) for k in range(n)], dtype=np.intp)
        bits, sizes = np.unique(of, return_counts=True)
        if len(bits) < 2:
            return xy, near, drawn, abreast
        found = []
        for bit in np.delete(bits, int(np.argmax(sizes))).tolist():   # the largest is joined by the others
            own = np.flatnonzero(of == bit)
            ends = np.intersect1d(own, loose)   # loose as drawn, whatever has been joined to it since
            ends = ends if len(ends) else own[np.linspace(0, len(own) - 1, min(len(own), ENDS_AT_ONCE)).astype(np.intp)]
            rest, best = np.flatnonzero(of != bit), (math.inf, 0, 0)
            for at in range(0, len(ends), ENDS_AT_ONCE):
                some = ends[at:at + ENDS_AT_ONCE]
                gap = np.hypot(xy[rest, 0] - xy[some, 0][:, None], xy[rest, 1] - xy[some, 1][:, None])
                i, j = np.unravel_index(int(np.argmin(gap)), gap.shape)
                best = min(best, (float(gap[i, j]), int(some[i]), int(rest[j])))
            found.append(best)
        for gap, a, b in sorted(found):
            if top(a) != top(b):
                join(a, b, GAP_COST * gap)


def _abreast(xy, near, reach: float) -> list[tuple[int, int, float]]:
    """The pairs of points this near each other and not next to each other along the line, with how far apart."""
    points = shapely.points(xy)
    a_s, b_s = shapely.STRtree(points).query(points, predicate="dwithin", distance=reach)
    keep = a_s < b_s
    a_s, b_s = a_s[keep], b_s[keep]
    apart = np.hypot(*(xy[a_s] - xy[b_s]).T)
    return [(a, b, d) for a, b, d in zip(a_s.tolist(), b_s.tolist(), apart.tolist())
            if all(b != c for c, _cost in near[a])]


def _with(near, pairs, cost: float):
    """The neighbours, with these pairs joined too, each at this cost over the gap between them."""
    if not pairs:
        return near
    out = [list(n) for n in near]
    for a, b, apart in pairs:
        out[a].append((b, cost + GAP_COST * apart))
        out[b].append((a, cost + GAP_COST * apart))
    return out


def _furthest(near, start: int, end: int | None = None, allowed=None):
    """(The node furthest from start along the line, or end once reached; each node's node before it.)"""
    cost, before, done = {start: 0.0}, {start: None}, set()
    heap, last = [(0.0, start)], start
    while heap:
        c, k = heapq.heappop(heap)
        if k in done:
            continue
        done.add(k)
        last = k
        if k == end:
            break
        for m, step in near[k]:
            if (allowed is None or allowed[m]) and c + step < cost.get(m, math.inf):
                cost[m], before[m] = c + step, k
                heapq.heappush(heap, (c + step, m))
    return last, before


def _back(before: dict, last: int) -> list[int]:
    path = [last]
    while before[path[-1]] is not None:
        path.append(before[path[-1]])
    return path[::-1]


def _length(xy, path) -> float:
    return float(np.hypot(*np.diff(xy[path], axis=0).T).sum())


def _other_way(xy, near, there: list[int], length: float) -> list[int] | None:
    """The way back round a ring, from the end of the route to its start; None when the line is not one."""
    if len(there) < 3:
        return None
    apart = min(max(APART_M, APART_SHARE * length), length / 8.0)
    points = shapely.points(xy)
    along = shapely.LineString(xy[there])
    shapely.prepare(along)
    allowed = ~shapely.dwithin(along, points, apart)
    for end in (there[0], there[-1]):
        allowed |= np.hypot(*(xy - xy[end]).T) <= 1.5 * apart
    last, before = _furthest(near, there[-1], there[0], allowed)
    if last != there[0]:
        return None
    back = _back(before, last)
    return back if _length(xy, back) <= RING_MOST * length else None


def _clockwise_from_top(xy, path: list[int]) -> list[int]:
    loop = path[:-1]
    x, y = xy[loop].T
    if float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)) > 0:
        loop = loop[::-1]
    k = int(np.argmax(xy[loop][:, 1]))
    loop = loop[k:] + loop[:k]
    return loop + loop[:1]


# The measures and their words ----------------------------------------------------------------------------------

@dataclass
class LineMeasures:
    """The numbers of a line, in metres on the ground."""
    route_m: float              # along the main route
    straight_m: float           # from its start to its end
    bearing: float              # the way from its start to its end
    ring: bool
    gaps: list
    total_m: float              # every carriageway, track, branch and side channel


def measure(shape: M.Shape, total_m: float) -> M.Measures | None:
    """A line's measures: its box, as an area's, and its length and bends."""
    if not shape.parts:
        return None
    geom, line, projection = shape.parts[0].geom, shape.line, shape.projection
    x0, y0, x1, y1 = geom.bounds
    corners = shapely.get_coordinates(shapely.oriented_envelope(geom))
    sides = np.diff(corners[:3], axis=0) if len(corners) >= 4 else np.array([corners[-1] - corners[0], (0.0, 0.0)])
    lengths = np.hypot(*sides.T)
    k = int(np.argmax(lengths))
    long_m, short_m = float(lengths[k]), float(lengths[1 - k])
    centre = geom.envelope.centroid if short_m <= 0 else shapely.oriented_envelope(geom).centroid
    lat, lon = projection.inverse(centre.x, centre.y)
    start, end = projection.inverse(*line.route[0]), projection.inverse(*line.route[-1])
    straight, bearing, _ = geodesy.inverse(*start, *end)
    return M.Measures(
        choice="whole", part=None, parts_total=1, parts=1, area_km2=0.0, tolerance_m=0.0, long_m=long_m,
        short_m=short_m, ratio=long_m / short_m if short_m > 0 else math.inf,
        long_bearing=math.degrees(math.atan2(*sides[k])) % 180.0, compact=0.0, solid=0.0, convex=0.0,
        centre_lat=lat, centre_lon=lon, width_m=float(x1 - x0), height_m=float(y1 - y0),
        line=LineMeasures(float(M.along_ground(projection, line.route)[-1]), straight, bearing, line.ring, line.gaps,
                          total_m))


def bends_words(m: LineMeasures, units: str) -> str:
    """ "Fairly straight: 93 kilometres along the main route, running east-north-east."."""
    length = words_mod.distance_text(m.route_m, units)
    if m.ring:
        return say("shape.line.ring", length=length)
    if m.straight_m <= NEARLY_RING * m.route_m:
        return say("shape.line.nearly_ring", length=length)
    winding = m.route_m / m.straight_m
    how = "straight" if winding < STRAIGHT else "gentle" if winding < GENTLE else "winding" if winding < WINDING \
        else "very_winding"
    return say("shape.line.bends", how=say(f"shape.line.{how}"), length=length, direction=M._point(m.bearing))


def describe(m: M.Measures, units: str = "metric") -> list[dict]:
    """The two measures of a line in order, as measures.describe gives an area's."""
    line, d = m.line, lambda metres: words_mod.distance_text(metres, units)
    tall = m.height_m >= m.width_m
    thin = max(m.height_m, m.width_m) > THIN * min(m.height_m, m.width_m)
    box = M.numbers(m, units)["long"]
    lengths = [say("shape.line.numbers.route", length=d(line.route_m))]
    if not line.ring:
        lengths.append(say("shape.line.numbers.straight", length=d(line.straight_m), direction=M._point(line.bearing)))
        lengths.append(say("shape.line.numbers.winding", ratio=M._two(line.route_m / max(line.straight_m, 1.0))))
    if line.gaps:
        lengths.append(say("shape.line.numbers.gaps", count=len(line.gaps), length=d(sum(line.gaps))))
    lengths.append(say("shape.line.numbers.total", length=d(line.total_m)))
    return [{"key": "long", "title": say("shape.titles.long"),
             "words": say("shape.line.thin_tall" if tall else "shape.line.thin_wide") if thin else M.long_words(m),
             "numbers": box if math.isfinite(m.ratio) else box[:-1]},
            {"key": "character", "title": say("shape.line.title"), "words": bends_words(line, units),
             "numbers": lengths}]
