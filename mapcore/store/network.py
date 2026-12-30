"""The network in the store (P5-T2a; NAV-5, NAV-6, NFR-1, PLT-4; design docs/plan/p5-t1-design.md sections 6 and 7).

Each open pack's network part is read a network record at a time (mapcore/packs/network.py), never whole: a
junction or a link is found from its number and the pack tile of its record, so nothing is listed in advance and
opening a pack costs nothing. Network mode (P5-T2b onwards) asks:

* junction(): a junction, with its links in their order, clockwise by the bearing each leaves it (a roundabout's
  exits in the order the traffic goes), each with the bearing it leaves this junction at;
* link(): a link, with its shape, its stop points in order along it, and its two ends;
* nearest(): the nearest point on a link of a network type to a point, and how far along the link it is;
* next_along(): from a point part way along a link, going one way, the next stop point of the categories asked
  for, or else the junction at the link's end;
* join(): where travel carries on from a junction in another pack (section 7): at an edge point, where a regional
  pack's network was cut, in the pack whose coverage holds the next stretch; and at any junction, in a more
  detailed pack whose coverage holds it, so coming back into a regional pack's coverage joins back to it;
* into_detail(): where a link of a less detailed pack, such as a world pack's main road, comes into a more detailed
  pack's coverage, and the link of the same road there, so travel joins back where the coverage begins (P5-T2n).

Which pack answers at a point is the store's: the regional packs whose coverage holds it, finest first, then the
world pack (AD-14). Every answer is worked out from a few network records, kept once read, so a move takes a few
milliseconds and leaves the rest of the 150 for speech (NFR-1); tools/time_network.py times it.

Lengths and distances along a link are in metres, scaled so the whole shape is the link's stored length, which was
measured on the ellipsoid from the unsimplified points; so a stop point's distance along, also stored, falls on the
shape where the build put it. Bearings are degrees clockwise from north.

Only the standard library and NumPy, so it runs in Pyodide; every offset is np.intp.
"""
from __future__ import annotations

import math
import threading
from collections import OrderedDict
from dataclasses import dataclass, field

import numpy as np

from mapcore.packs import network as packnet, tiles
from mapcore.packs.pack import DamagedRecord

SCALE = packnet.SCALE
SECTIONS = ("bridge", "tunnel", "culvert")   # the stop points that are a stretch of their link (P6-T86)
KEPT = 300            # records kept, with what is worked out from them: a walk's few hundred
JOIN_M = 10.0         # rule 2 of joining across packs: a link within this of an edge point carries on (design 7)
NEAREST_M = 50.0      # nearest()'s reach unless asked for another
BESIDE = "beside:"     # a stop category for the points of a layer beside the road: "beside:" and the layer id (P5-T13t)
BESIDE_M = 15.0       # a point this near a link's line is beside the road (P5-T13t, DP292)
BESIDE_END_M = 1.0    # a point whose nearest point on the line is this near an end is at a junction, so left out
DETAIL_STEP_M = 100.0  # into_detail() looks this often along a link for where a more detailed coverage begins
_R = 6_371_008.8      # the mean radius, for lengths along a shape that are scaled to the stored length anyway
_M_LAT = 111_132.95   # metres in a degree of latitude, for the flat measure round a point in nearest()
_M_LON = 111_319.49   # metres in a degree of longitude on the equator
_ONE_WAY_FORWARDS, _ONE_WAY_BACKWARDS, _ROUNDABOUT, _FLOWS, _OFF_COVERAGE, _SLIP = 1, 2, 4, 8, 16, 32


@dataclass(frozen=True)
class JunctionId:
    """A junction: its pack (the store's number for it), network type and number, and the pack tile of its record
    (at the network's tile level), worked out from its position."""
    pack: int
    network_type: str
    number: int
    x: int
    y: int


@dataclass(frozen=True)
class LinkId:
    """A link: its pack, network type and number, and the pack tile of a record that stores it."""
    pack: int
    network_type: str
    number: int
    x: int
    y: int


@dataclass(frozen=True)
class Stop:
    """A stop point on a link: how far along it, its category (bus stop, pedestrian crossing, level crossing,
    station, bridge, tunnel, culvert), its words (such as a bus stop's name), its feature, and a bridge's or
    tunnel's length (0 for others)."""
    link: LinkId
    along_m: float
    category: str
    words: str | None
    feature: str | None
    length_m: float


@dataclass(eq=False)
class Link:
    """A link of a network: from its start junction to its end junction, along its shape."""
    id: LinkId
    name: str | None
    ref: str | None
    kind: str
    link_class: str
    flags: int
    partner: int              # the other carriageway's link number, for a pair; 0 for none
    feature: str | None
    length_m: float
    leave: float              # the bearing it leaves its start at
    arrive: float             # the bearing it arrives at its end at
    left: str | None          # for a border, the areas on its left and right
    right: str | None
    start: JunctionId
    end: JunctionId
    shape: np.ndarray         # its points, (longitude, latitude), from start to end
    stops: tuple[Stop, ...]   # in order along it
    _along: np.ndarray = field(repr=False, default=None)   # each shape point's distance along, in metres
    to: tuple[str, ...] = ()  # a slip road's destinations, as its signs give them (P5-T13e)

    @property
    def one_way(self) -> str | None:
        """"forwards" or "backwards" for a one-way link, else None."""
        if self.flags & _ONE_WAY_FORWARDS:
            return "forwards"
        if self.flags & _ONE_WAY_BACKWARDS:
            return "backwards"
        return None

    @property
    def roundabout(self) -> bool:
        return bool(self.flags & _ROUNDABOUT)

    @property
    def flows(self) -> bool:
        """A waterway that flows, from its start (upstream) to its end."""
        return bool(self.flags & _FLOWS)

    @property
    def slip(self) -> bool:
        """A slip road of a motorway or trunk road (P5-T13e)."""
        return bool(self.flags & _SLIP)

    @property
    def off_coverage(self) -> bool:
        """Not wholly inside its regional pack's coverage."""
        return bool(self.flags & _OFF_COVERAGE)

    @property
    def is_loop(self) -> bool:
        return self.start == self.end

    @property
    def along(self) -> np.ndarray:
        if self._along is None:
            lon, lat = self.shape[:, 0], self.shape[:, 1]
            steps = _sphere_m(lat[:-1], lon[:-1], lat[1:], lon[1:])
            total = float(steps.sum())
            cum = np.zeros(len(self.shape), dtype=np.float64)
            np.cumsum(steps, out=cum[1:])
            if total > 0:
                cum *= self.length_m / total
            self._along = cum
        return self._along

    def point_at(self, along_m: float) -> tuple[float, float]:
        """The point (latitude, longitude) the distance along it."""
        cum = self.along
        d = min(max(float(along_m), 0.0), float(cum[-1]))
        i = int(min(max(np.searchsorted(cum, d, side="right") - 1, 0), len(cum) - 2))
        span = cum[i + 1] - cum[i]
        t = (d - cum[i]) / span if span > 0 else 0.0
        lon = self.shape[i, 0] + (_wrap(self.shape[i + 1, 0] - self.shape[i, 0])) * t
        lat = self.shape[i, 1] + (self.shape[i + 1, 1] - self.shape[i, 1]) * t
        return float(lat), float(_wrap(lon))

    def bearing_at(self, along_m: float, forwards: bool = True) -> float:
        """The bearing of the stretch of shape at the distance along it, going forwards (towards its end) or back.
        At a shape point, the stretch ahead in the way of going."""
        cum = self.along
        d = min(max(float(along_m), 0.0), float(cum[-1]))
        if forwards:
            i = int(min(max(np.searchsorted(cum, d, side="right") - 1, 0), len(cum) - 2))
            a, b = self.shape[i], self.shape[i + 1]
        else:
            i = int(min(max(np.searchsorted(cum, d, side="left"), 1), len(cum) - 1))
            a, b = self.shape[i], self.shape[i - 1]
        return _bearing(a[1], a[0], b[1], b[0])

    def piece(self, from_m: float, to_m: float) -> np.ndarray:
        """The shape between two distances along it, as points (latitude, longitude), in the order from from_m to
        to_m: the real shape a move along it covers, for the search for what it crossed and passed."""
        lo, hi = sorted((float(from_m), float(to_m)))
        cum = self.along
        inside = np.flatnonzero((cum > lo) & (cum < hi))
        pts = [self.point_at(lo)] + [(float(self.shape[i, 1]), float(self.shape[i, 0])) for i in inside.tolist()] \
            + [self.point_at(hi)]
        out = np.array(pts, dtype=np.float64)
        return out if from_m <= to_m else out[::-1].copy()

    def locate(self, lat: float, lon: float) -> tuple[float, float]:
        """The distance along it of its nearest point to a point, and how far the point is from it, in metres."""
        d, along = _nearest_on(self.shape[:, 0], self.shape[:, 1], np.zeros(len(self.shape) - 1, np.intp),
                               self.along, lat, lon)
        return float(along[0]), float(d[0])


@dataclass(frozen=True)
class LinkEnd:
    """A link as seen from one of its junctions: the link, whether it starts there, and the bearing it leaves the
    junction at. The far junction is where it goes."""
    link: Link
    at_start: bool
    bearing: float

    @property
    def far(self) -> JunctionId:
        return self.link.end if self.at_start else self.link.start

    @property
    def forwards(self) -> bool:
        """Whether leaving the junction along it is going forwards along the link."""
        return self.at_start


@dataclass(eq=False)
class Junction:
    id: JunctionId
    lat: float
    lon: float
    units: tuple[int, int]     # its position in whole ten-millionths of a degree, (x, y): an edge point's is a
    kind: str                  # real OpenStreetMap point's, by which packs join
    ends: tuple[LinkEnd, ...]  # its links in order
    main: int                  # a confluence's main river, a link number; 0 for none
    water: str | None          # a mouth's sea or lake
    ref: str | None = None     # a motorway junction's number, such as "5" (P5-T13e)
    name: str | None = None    # its name; at a road left out (P5-T13d), the road's name or number

    def end_towards(self, bearing: float) -> LinkEnd | None:
        """The link leaving it nearest in bearing to a bearing."""
        if not self.ends:
            return None
        return min(self.ends, key=lambda e: _angle(e.bearing, bearing))


@dataclass(frozen=True)
class OnLink:
    """A point on a link: how far along it, where, and how far from the point asked about."""
    link: Link
    along_m: float
    lat: float
    lon: float
    away_m: float


@dataclass(frozen=True)
class Next:
    """Where travel along a link stops next: a stop point, or the junction at the link's end. along_m is where on
    the link; distance_m how far from where travel started."""
    along_m: float
    distance_m: float
    stop: Stop | None = None
    junction: JunctionId | None = None


@dataclass(frozen=True)
class Joined:
    """Where travel carries on in another pack: at a junction there (rule 1), or part way along a link there
    (rule 2), going forwards or back along it, away from the coverage left."""
    junction: Junction | None = None
    on: OnLink | None = None
    forwards: bool = True


def _wrap(d):
    return (d + 180.0) % 360.0 - 180.0


def _angle(a: float, b: float) -> float:
    return abs(_wrap(a - b))


def _bearing(lat1, lon1, lat2, lon2) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dl = math.radians(_wrap(lon2 - lon1))
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return math.degrees(math.atan2(y, x)) % 360.0


def _sphere_m(lat1, lon1, lat2, lon2) -> np.ndarray:
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dl = np.radians(_wrap(np.asarray(lon2) - np.asarray(lon1)))
    h = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * _R * np.arcsin(np.minimum(1.0, np.sqrt(h)))


def _nearest_on(lon: np.ndarray, lat: np.ndarray, seg_line: np.ndarray, cum: np.ndarray, qlat: float, qlon: float,
                firsts: np.ndarray | None = None):
    """For each line of points (lon, lat), segments seg_line naming each segment's line, and each point's distance
    along its line (cum): the distance of each line's nearest point to (qlat, qlon), and that point's distance
    along. Measured flat round the point, which is near enough within the few hundred metres asked about. firsts
    gives each line's first point (None: one line from point 0). Lines with no segment get infinity."""
    kx = _M_LON * math.cos(math.radians(qlat))
    x = _wrap(lon - qlon) * kx
    y = (lat - qlat) * _M_LAT
    if firsts is None:
        firsts = np.zeros(1, np.intp)
    n_lines = len(firsts)
    # The segments: each point but the last of its line.
    last = np.zeros(len(lon), dtype=bool)
    ends = np.append(firsts[1:], len(lon)) - 1
    last[ends] = True
    a = np.flatnonzero(~last)
    seg_line = seg_line[a] if len(seg_line) == len(lon) else seg_line
    ax, ay, bx, by = x[a], y[a], x[a + 1], y[a + 1]
    dx, dy = bx - ax, by - ay
    span = dx * dx + dy * dy
    with np.errstate(invalid="ignore", divide="ignore"):
        t = np.where(span > 0, -(ax * dx + ay * dy) / span, 0.0)
    t = np.clip(t, 0.0, 1.0)
    px, py = ax + t * dx, ay + t * dy
    d = np.hypot(px, py)
    along = cum[a] + t * (cum[a + 1] - cum[a])
    best_d = np.full(n_lines, np.inf)
    best_a = np.zeros(n_lines)
    if len(a):
        order = np.lexsort((d, seg_line))
        first = np.ones(len(order), dtype=bool)
        first[1:] = seg_line[order][1:] != seg_line[order][:-1]
        pick = order[first]
        best_d[seg_line[pick]] = d[pick]
        best_a[seg_line[pick]] = along[pick]
    return best_d, best_a


class _Record:
    """One network record read, with what is worked out from it once: its junctions' and links' numbers in order,
    its shapes in degrees, and each shape point's distance along its link."""

    def __init__(self, tile: packnet.NetworkTile, words: dict):
        self.tile = tile
        c = tile.columns
        self.junctions = c["junction_number"].astype(np.int64)
        self.links = c["link_number"].astype(np.int64)
        self.words = words
        self._shapes = None
        self._stops_by_link = None
        self._made: dict[int, Link] = {}
        self.sections: list | None = None   # Networks.sections' answer for it (P6-T85, P6-T86)

    def junction_index(self, number: int) -> int | None:
        i = int(np.searchsorted(self.junctions, number))
        return i if i < len(self.junctions) and int(self.junctions[i]) == number else None

    def link_index(self, number: int) -> int | None:
        i = int(np.searchsorted(self.links, number))
        return i if i < len(self.links) and int(self.links[i]) == number else None

    @property
    def shapes(self):
        """The shapes' points (lon, lat), each line's first point (np.intp), each point's line, and each point's
        distance along its link, scaled to the link's length."""
        if self._shapes is None:
            pts, offsets = self.tile.shape_points()
            offsets = np.asarray(offsets, dtype=np.intp)
            counts = np.diff(offsets)
            line = np.repeat(np.arange(len(counts), dtype=np.intp), counts)
            lon, lat = pts[:, 0].astype(np.float64), pts[:, 1].astype(np.float64)
            cum = np.zeros(len(pts), dtype=np.float64)
            if len(pts) > 1:
                steps = _sphere_m(lat[:-1], lon[:-1], lat[1:], lon[1:])
                steps[line[1:] != line[:-1]] = 0.0
                np.cumsum(steps, out=cum[1:])
                firsts = offsets[:-1]
                base = cum[firsts]
                cum -= np.repeat(base, counts)
                total = cum[np.maximum(offsets[1:] - 1, firsts)]
                length = self.tile.columns["link_length_dm"].astype(np.float64) / 10.0
                with np.errstate(invalid="ignore", divide="ignore"):
                    k = np.where(total > 0, length / total, 0.0)
                cum *= np.repeat(k, counts)
            self._shapes = (lon, lat, offsets, line, cum)
        return self._shapes

    def stops_of(self, i: int) -> list[int]:
        if self._stops_by_link is None:
            sl = self.tile.columns["stop_link"].astype(np.int64)
            out: dict[int, list[int]] = {}
            for k, number in enumerate(sl.tolist()):
                out.setdefault(number, []).append(k)
            self._stops_by_link = out
        return self._stops_by_link.get(int(self.links[i]), [])


class Networks:
    """The networks of the store's packs. Questions may come from any thread."""

    def __init__(self, store):
        self._store = store
        self._lock = threading.Lock()
        self._kept: OrderedDict[tuple, _Record | None] = OrderedDict()
        self._about: dict[int, dict | None] = {}
        self._beside: OrderedDict[tuple, tuple] = OrderedDict()   # each link's points beside the road (P5-T13t)

    # The packs and their records ------------------------------------------------------------------------------

    def _pack(self, p: int):
        return self._store._indexes[p].pack

    def about(self, p: int) -> dict | None:
        """Pack p's network record, or None for a pack without a network."""
        if p not in self._about:
            try:
                self._about[p] = self._pack(p).network()
            except DamagedRecord as exc:
                self._store._note(exc)
                self._about[p] = None
        return self._about[p]

    def level(self, p: int) -> int:
        return int(self.about(p)["tile_level"])

    def has(self, p: int, network_type: str) -> bool:
        about = self.about(p)
        return bool(about) and network_type in about["types"]

    @property
    def any(self) -> bool:
        """Whether any open pack has a network."""
        return any(self.about(p) for p in range(len(self._store._indexes)))

    def answering(self, lat: float, lon: float, network_type: str) -> list[int]:
        """The packs with the network type that answer at a point, most detailed first."""
        return [p for p in self._store._covering(lat, lon) if self.has(p, network_type)]

    def types_at(self, lat: float, lon: float) -> list[str]:
        """The network types of the packs answering at a point, in the most detailed pack's order first."""
        out: list[str] = []
        for p in self._store._covering(lat, lon):
            about = self.about(p)
            for t in (about or {}).get("types", ()):
                if t not in out:
                    out.append(t)
        return out

    def _record(self, p: int, network_type: str, x: int, y: int) -> _Record | None:
        key = (p, network_type, x, y)
        with self._lock:
            if key in self._kept:
                self._kept.move_to_end(key)
                return self._kept[key]
        made = None
        if self.has(p, network_type):
            try:
                tile = self._pack(p).network_tile(network_type, x, y)
            except DamagedRecord as exc:
                self._store._note(exc)
                tile = None
            if tile is not None:
                made = _Record(tile, self.about(p)["types"][network_type])
        with self._lock:
            self._kept[key] = made
            while len(self._kept) > KEPT:
                self._kept.popitem(last=False)
        return made

    def _tile_of(self, p: int, ux: int, uy: int) -> tuple[int, int]:
        return packnet.tile_of_units(int(ux), int(uy), self.level(p))

    # Bridges, tunnels and culverts, for the drawn map (P6-T85, P6-T86) ----------------------------------------

    def sections(self, p: int, intervals, south: float, north: float):
        """The bridges, tunnels and culverts of every network type but the borders in pack p, in the network records
        that a view reaches: intervals are its (west, east) longitudes. A generator, one list for each record:
        [(key, category, feature, shape)], the category "bridge", "tunnel" or "culvert", the key the same wherever a
        link is stored twice, the shape (latitude, longitude) points along the stretch.
        A river under a bridge has the bridge as a stop point too, but with no length, so it is not one of these."""
        about = self.about(p)
        if not about:
            return
        level = self.level(p)
        for network_type in about["types"]:
            if network_type.startswith("borders"):
                continue
            for west, east in intervals:
                x0, y0 = tiles.tile_of(west, south, level)
                x1, y1 = tiles.tile_of(east, north, level)
                for y in range(min(y0, y1), max(y0, y1) + 1):
                    for x in range(x0, x1 + 1):
                        rec = self._record(p, network_type, x, y)
                        if rec is not None:
                            yield self._sections_in(rec, p, network_type)

    def _sections_in(self, rec: _Record, p: int, network_type: str) -> list:
        if rec.sections is None:
            c, cats = rec.tile.columns, rec.words["stop_categories"]
            codes = [cats.index(k) for k in SECTIONS if k in cats]
            hit = np.flatnonzero(np.isin(c["stop_category"], codes) & (c["stop_length_dm"] > 0))
            made = []
            for number in sorted(set(c["stop_link"][hit].tolist())):
                link = self._link_in(rec, p, network_type, int(number))
                if link is None or link.feature is None:
                    continue
                for s in link.stops:
                    if s.category in SECTIONS and s.length_m > 0:
                        made.append(((p, network_type, int(number), s.along_m), s.category, link.feature,
                                     link.piece(s.along_m - s.length_m / 2, s.along_m + s.length_m / 2)))
            rec.sections = made
        return rec.sections

    # Junctions and links --------------------------------------------------------------------------------------

    def junction(self, jid: JunctionId) -> Junction | None:
        """A junction with its links in order, or None where its record is missing or damaged."""
        rec = self._record(jid.pack, jid.network_type, jid.x, jid.y)
        i = None if rec is None else rec.junction_index(jid.number)
        if i is None:
            return None
        c = rec.tile.columns
        ends = []
        for signed in rec.tile.links_at(i):
            link = self._link_in(rec, jid.pack, jid.network_type, abs(signed))
            if link is None:
                continue
            at_start = signed > 0
            bearing = link.leave if at_start else (link.arrive + 180.0) % 360.0
            ends.append(LinkEnd(link, at_start, bearing))
        ux, uy = int(c["junction_x"][i]), int(c["junction_y"][i])
        kinds = rec.words["junction_kinds"]
        k = int(c["junction_kind"][i])
        return Junction(jid, uy / SCALE, ux / SCALE, (ux, uy), kinds[k] if k < len(kinds) else "junction",
                        tuple(ends), int(c["junction_main"][i]), rec.tile.feature(int(c["junction_water"][i])),
                        rec.tile.name(int(c["junction_ref"][i])), rec.tile.name(int(c["junction_name"][i])))

    def link(self, lid: LinkId) -> Link | None:
        rec = self._record(lid.pack, lid.network_type, lid.x, lid.y)
        return None if rec is None else self._link_in(rec, lid.pack, lid.network_type, lid.number)

    def link_near(self, p: int, network_type: str, number: int, x: int, y: int) -> Link | None:
        """A link by its number, looked for in the record of pack tile (x, y) and then the eight round it: for a
        pair's partner or a confluence's main river, which are stored near."""
        for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            rec = self._record(p, network_type, x + dx, y + dy)
            if rec is not None:
                found = self._link_in(rec, p, network_type, number)
                if found is not None:
                    return found
        return None

    def partner(self, link: Link) -> Link | None:
        """The other carriageway of a pair, or None."""
        if not link.partner:
            return None
        return self.link_near(link.id.pack, link.id.network_type, link.partner, link.id.x, link.id.y)

    def _link_in(self, rec: _Record, p: int, network_type: str, number: int) -> Link | None:
        i = rec.link_index(number)
        if i is None:
            return None
        made = rec._made.get(i)
        if made is not None:
            return made
        c, t, w = rec.tile.columns, rec.tile, rec.words
        lon, lat, offsets, _line, cum = rec.shapes
        a, b = int(offsets[i]), int(offsets[i + 1])
        shape = np.stack([lon[a:b], lat[a:b]], axis=1)
        level = self.level(p)
        start_xy = packnet.tile_of_units(int(round(lon[a] * SCALE)), int(round(lat[a] * SCALE)), level)
        end_xy = packnet.tile_of_units(int(round(lon[b - 1] * SCALE)), int(round(lat[b - 1] * SCALE)), level)
        lid = LinkId(p, network_type, number, rec.tile.x, rec.tile.y)
        cats = w["stop_categories"]
        stops = []
        for s in rec.stops_of(i):
            cat = int(c["stop_category"][s])
            stops.append(Stop(lid, float(c["stop_along_dm"][s]) / 10.0, cats[cat] if cat < len(cats) else "",
                              t.name(int(c["stop_words"][s])), t.feature(int(c["stop_feature"][s])),
                              float(c["stop_length_dm"][s]) / 10.0))
        stops.sort(key=lambda s: s.along_m)
        kinds, classes = w["kinds"], w["classes"]
        kind, cls = int(c["link_kind"][i]), int(c["link_class"][i])
        made = Link(
            id=lid, name=t.name(int(c["link_name"][i])), ref=t.name(int(c["link_ref"][i])),
            kind=kinds[kind] if kind < len(kinds) else "", link_class=classes[cls] if cls < len(classes) else "",
            flags=int(c["link_flags"][i]), partner=int(c["link_partner"][i]),
            feature=t.feature(int(c["link_feature"][i])), length_m=float(c["link_length_dm"][i]) / 10.0,
            leave=float(c["link_leave"][i]) / 10.0, arrive=float(c["link_arrive"][i]) / 10.0,
            left=t.feature(int(c["link_left"][i])), right=t.feature(int(c["link_right"][i])),
            start=JunctionId(p, network_type, int(c["link_start"][i]), *start_xy),
            end=JunctionId(p, network_type, int(c["link_end"][i]), *end_xy),
            shape=shape, stops=tuple(stops), _along=cum[a:b].copy(),
            to=tuple(v for v in (t.name(int(c["link_to"][i])) or "").split(";") if v))
        rec._made[i] = made
        return made

    def junction_at(self, p: int, network_type: str, ux: int, uy: int) -> Junction | None:
        """Pack p's junction at exactly a position in whole ten-millionths of a degree, or None."""
        if not self.has(p, network_type):
            return None
        x, y = self._tile_of(p, ux, uy)
        rec = self._record(p, network_type, x, y)
        if rec is None:
            return None
        c = rec.tile.columns
        hit = np.flatnonzero((c["junction_x"] == ux) & (c["junction_y"] == uy))
        if not len(hit):
            return None
        return self.junction(JunctionId(p, network_type, int(rec.junctions[int(hit[0])]), x, y))

    # Questions ------------------------------------------------------------------------------------------------

    def nearest(self, lat: float, lon: float, network_type: str, within_m: float = NEAREST_M,
                classes=None, pack: int | None = None, accept=None) -> OnLink | None:
        """The nearest point to (lat, lon) on a link of a network type, within within_m, from the most detailed pack
        answering there (or pack p alone, given); None where there is none. classes, given, keeps only links of
        those classes (road, service, path...); accept, given, is asked of each Link found and keeps those it
        says yes to."""
        packs = [pack] if pack is not None else self.answering(lat, lon, network_type)
        for p in packs:
            if not self.has(p, network_type):
                continue
            found = self._nearest_in(p, lat, lon, network_type, within_m, classes, accept)
            if found is not None or pack is None:
                return found
        return None

    def _nearest_in(self, p, lat, lon, network_type, within_m, classes, accept) -> OnLink | None:
        level = self.level(p)
        dlat = within_m / _M_LAT
        dlon = within_m / max(_M_LON * math.cos(math.radians(lat)), 1.0)
        x0, y0 = packnet.tile_of_units(int(round((lon - dlon) * SCALE)), int(round((lat - dlat) * SCALE)), level)
        x1, y1 = packnet.tile_of_units(int(round((lon + dlon) * SCALE)), int(round((lat + dlat) * SCALE)), level)
        # The records of the pack tiles in reach, and of the pack tiles holding the links passing through them.
        wanted: dict[tuple[int, int], set | None] = {}
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                rec = self._record(p, network_type, x, y)
                if rec is None:
                    continue
                wanted[(x, y)] = None
                c = rec.tile.columns
                for number, px, py in zip(c["passing_link"].tolist(), c["passing_x"].tolist(),
                                          c["passing_y"].tolist()):
                    if wanted.get((px, py), set()) is not None:
                        wanted.setdefault((px, py), set()).add(number)
        best: tuple[float, float, _Record, int] | None = None
        for (x, y), numbers in wanted.items():
            rec = self._record(p, network_type, x, y)
            if rec is None or not len(rec.links):
                continue
            keep = np.ones(len(rec.links), dtype=bool)
            if numbers is not None:
                keep &= np.isin(rec.links, np.fromiter(numbers, dtype=np.int64))
            if classes is not None:
                cls = rec.words["classes"]
                codes = [k for k, name in enumerate(cls) if name in set(classes)]
                keep &= np.isin(rec.tile.columns["link_class"], codes)
            if not keep.any():
                continue
            lons, lats, offsets, line, cum = rec.shapes
            d, along = _nearest_on(lons, lats, line, cum, lat, lon, offsets[:-1])
            d = np.where(keep, d, np.inf)
            for i in np.argsort(d).tolist():
                if not math.isfinite(d[i]) or d[i] > within_m:
                    break
                if best is not None and d[i] >= best[0]:
                    break
                if accept is not None and not accept(self._link_in(rec, p, network_type, int(rec.links[i]))):
                    continue
                best = (float(d[i]), float(along[i]), rec, i)
                break
        if best is None:
            return None
        d, along, rec, i = best
        link = self._link_in(rec, p, network_type, int(rec.links[i]))
        at_lat, at_lon = link.point_at(along)
        return OnLink(link, along, at_lat, at_lon, d)

    def next_along(self, link: Link, along_m: float, forwards: bool, stops=()) -> Next:
        """From a point the distance along a link, going forwards (towards its end) or back: the next stop point of
        the categories in stops (none unless asked), or else the junction at the end gone towards. A stop point
        under half a metre ahead is the one you are at, so not next."""
        cats = set(stops)
        here = float(along_m)
        if cats:
            points = link.stops
            beside = sorted(c[len(BESIDE):] for c in cats if c.startswith(BESIDE))
            if beside:   # the points of the layers chosen beside the road, in order along with the link's own
                points = sorted(points + self.beside(link, tuple(beside)), key=lambda s: s.along_m)
            ahead = [s for s in points if (s.category in cats or s.category == "beside")
                     and (s.along_m > here + 0.5 if forwards else s.along_m < here - 0.5)]
            if ahead:
                s = ahead[0] if forwards else ahead[-1]
                return Next(s.along_m, abs(s.along_m - here), stop=s)
        if forwards:
            return Next(link.length_m, max(link.length_m - here, 0.0), junction=link.end)
        return Next(0.0, max(here, 0.0), junction=link.start)

    def beside(self, link: Link, layers: tuple) -> tuple:
        """The points of the layers given within BESIDE_M of a link's line, as stop points of the category "beside"
        in order along it (P5-T13t, DP292): each with its feature and its name as words, at the distance along the
        line of its nearest point. Worked out from the store's points when asked, so no build is needed, and kept
        for the link. A point nearest to an end of the link is at the junction, so left out, and a feature the link
        already has as a stop point of its own, such as a bus stop, is not said twice."""
        key = (link.id, layers)
        with self._lock:
            if key in self._beside:
                self._beside.move_to_end(key)
                return self._beside[key]
        lons, lats = link.shape[:, 0], link.shape[:, 1]
        pad_lat = BESIDE_M / _M_LAT
        south, north = float(lats.min()) - pad_lat, float(lats.max()) + pad_lat
        cos = max(math.cos(math.radians(min(89.0, max(abs(south), abs(north))))), 1e-6)
        pad_lon = BESIDE_M / (_M_LON * cos)
        wraps = float(lons.max()) - float(lons.min()) > 180.0
        if wraps:   # a link across the 180 degree line: west is its most westerly point east of the line
            west, east = float(lons[lons > 0].min()) - pad_lon, float(lons[lons < 0].max()) + pad_lon
        else:
            west, east = float(lons.min()) - pad_lon, float(lons.max()) + pad_lon
        own = {s.feature for s in link.stops if s.feature}
        found = []
        for layer in layers:
            for area, lat, lon in self._store.points_by_box(south, west, north, east, layer):
                if area.id in own:
                    continue
                along, d = link.locate(lat, lon)
                if d <= BESIDE_M and BESIDE_END_M < along < link.length_m - BESIDE_END_M:
                    own.add(area.id)
                    found.append(Stop(link.id, along, "beside", str(area.name), area.id, 0.0))
        out = tuple(sorted(found, key=lambda s: (s.along_m, s.feature)))
        with self._lock:
            self._beside[key] = out
            while len(self._beside) > KEPT:
                self._beside.popitem(last=False)
        return out

    def onward(self, junction: Junction, came_by: Link) -> LinkEnd | None:
        """At a name change point, the link travel passes on to: the other of its two. None elsewhere."""
        if junction.kind != "name change point":
            return None
        others = [e for e in junction.ends if e.link is not came_by and e.link.id != came_by.id]
        return others[0] if len(others) == 1 else None

    # Joining across packs (design section 7) -----------------------------------------------------------------

    def join(self, junction: Junction, came_by: Link | None = None) -> Joined | None:
        """Where travel arriving at a junction carries on in another pack, or None to stay in this one (or, at an
        edge point, where no pack goes on, so it is a dead end).

        An edge point is where a regional pack's network was cut: the packs whose coverage holds it are asked, most
        detailed first, and then the world pack; an edge point on the 180 degree line is its own pack's point at
        the other longitude. Any other junction joins a more detailed pack whose coverage holds it, so travel in
        the world pack comes back to the regional pack's streets.

        In each pack asked: rule 1, a junction at exactly the same position; failing that rule 2, the nearest
        point within JOIN_M on a link of the same network type and feature, or failing that the same name or
        number, going on away from the coverage left."""
        jid = junction.id
        t = jid.network_type
        edge = junction.kind == "edge point"
        store = self._store
        if edge:
            ux, uy = junction.units
            if abs(ux) == 180 * SCALE:
                there = self.junction_at(jid.pack, t, -ux, uy)
                if there is not None:
                    return Joined(junction=there)
            asked = [p for p in self.answering(junction.lat, junction.lon, t) if p != jid.pack]
        else:
            asked = [p for p in self.answering(junction.lat, junction.lon, t) if p < jid.pack]
        for p in asked:
            there = self.junction_at(p, t, *junction.units)
            if there is not None:
                return Joined(junction=there)
            found = self._rule_two(p, junction, came_by)
            if found is not None:
                return found
        return None

    def into_detail(self, link: Link, from_m: float, to_m: float) -> tuple[float, Joined] | None:
        """Travelling along a link of a less detailed pack, such as the world pack, from one distance along it to
        another: where the line first comes into the coverage of a more detailed pack with its network type, and
        the link there it carries on along, by rule 2 (P5-T2n, design 7). So travel along a main road of the world
        pack comes back to the regional pack's streets where its coverage begins, not at the world pack's next
        junction, which can be many kilometres on. Returns how far along this link that is, with the link joined
        and the way along it nearest the way you travel; None where the line does not come into such a coverage
        on the way, or no link of the same road is there. Only a line coming in from outside counts: one that
        starts inside, as where travel was put on it there, is left alone."""
        t = link.id.network_type
        store = self._store
        finer = [p for p in range(link.id.pack) if self.has(p, t) and store.coverage(p) is not None]
        if not finer or abs(to_m - from_m) < 1e-6:
            return None
        lon, lat = link.shape[:, 0], link.shape[:, 1]
        west, east, south, north = float(lon.min()), float(lon.max()), float(lat.min()), float(lat.max())
        finer = [p for p in finer if store.coverage(p).meets_box((west, south, east, north))]
        if not finer:
            return None

        def inside(at_m: float) -> list[int]:
            plat, plon = link.point_at(at_m)
            return [p for p in finer if store.coverage(p).covers(plat, plon)]

        if inside(from_m):
            return None
        sign = 1.0 if to_m > from_m else -1.0
        steps = max(1, int(math.ceil(abs(to_m - from_m) / DETAIL_STEP_M)))
        before = from_m
        for i in range(1, steps + 1):
            at = from_m + (to_m - from_m) * i / steps
            if not inside(at):
                before = at
                continue
            lo, hi = before, at          # outside at lo, inside at hi: narrow down to where it comes in
            while abs(hi - lo) > 1.0:
                mid = (lo + hi) / 2.0
                if inside(mid):
                    hi = mid
                else:
                    lo = mid
            plat, plon = link.point_at(hi)
            going = link.bearing_at(hi, sign > 0)
            for p in inside(hi):
                for test in (lambda k: link.feature is not None and k.feature == link.feature,
                             lambda k: (link.name is not None and k.name == link.name)
                             or (link.ref is not None and k.ref == link.ref)):
                    on = self.nearest(plat, plon, t, within_m=JOIN_M, pack=p, accept=test)
                    if on is not None:
                        forwards = _angle(on.link.bearing_at(on.along_m, True), going) <= 90.0
                        return hi, Joined(on=on, forwards=forwards)
            return None   # it comes in, but no link of the same road is there: it stays in this pack
        return None

    def _rule_two(self, p: int, junction: Junction, came_by: Link | None) -> Joined | None:
        t = junction.id.network_type
        if came_by is None:
            came = [e.link for e in junction.ends]
        else:
            came = [came_by]
        for test in (lambda k, c: c.feature is not None and k.feature == c.feature,
                     lambda k, c: (c.name is not None and k.name == c.name) or (c.ref is not None and k.ref == c.ref)):
            for c in came:
                on = self.nearest(junction.lat, junction.lon, t, within_m=JOIN_M, pack=p,
                                  accept=lambda k, c=c, test=test: test(k, c))
                if on is not None:
                    return Joined(on=on, forwards=self._away(on, junction, c))
        return None

    def _away(self, on: OnLink, junction: Junction, came: Link) -> bool:
        """Which way along the link joined goes on away from the coverage left: the way whose point 30 metres on
        the coverage of the pack left does not hold, else the way nearest the bearing travel arrived at."""
        cov = self._store.coverage(junction.id.pack)
        if cov is not None:
            outside = []
            for forwards in (True, False):
                d = on.along_m + (30.0 if forwards else -30.0)
                lat, lon = on.link.point_at(d)
                outside.append(not cov.covers(lat, lon))
            if outside[0] != outside[1]:
                return outside[0]
        # The bearing travel arrived at: along the link came by, into the junction.
        if came.end == junction.id:
            arriving = came.arrive
        else:
            arriving = (came.leave + 180.0) % 360.0
        ahead = on.link.bearing_at(on.along_m, True)
        return _angle(ahead, arriving) <= 90.0
