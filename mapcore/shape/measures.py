"""The measures of an area's shape, for shape mode (P6-T25; DP331 to DP334, docs/plan/phase-6.md batch 3).

What shape is this area, for someone who cannot see it? Two measures, each said in words first, with its numbers in
the Information panel:

1. Tall or wide: its height against its width with north at the top; among its numbers, the optimised bounding box.
2. Shape and outline: the Polsby-Popper score, solidity and convexity, put together in plain words.

There were seven; the PO kept these, as hearing the shape tells more than the others did (P6-T72, P6-T73).

The view can be turned to the long side of the optimised bounding box, and the slice lines are drawn across it.

Measuring fairly:

* Each shape is measured in a Lambert azimuthal equal-area projection centred on itself, so an area across the
  180 degree line is one shape, and nothing is stretched near the poles. Areas are true; distances near enough
  over one country.
* Two copies of the outline. Area and the number of parts come from the outline as read. What uses the
  outline's length comes from a copy simplified to SIMPLIFY_SHARE of the shape's own long side, its points
  re-spaced evenly at that distance, so the Isle of Wight and Great Britain are judged alike.

Nothing here reads a pack: the session gives the outline (Store.outline) and the neighbours' outlines, which
part the coast from the land border. Every word is in templates.yaml, under "shape".
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from mapcore.describe import say, templates
from mapcore.describe import words as words_mod
from mapcore.geo import formats

EARTH_R = 6_371_008.8          # the mean radius, metres
SIMPLIFY_SHARE = 1 / 200       # the simplified copy's tolerance and spacing, as a share of the long side (P6-T25c)
SLICES = 10                    # the slice lines cut the long side into this many
GRID_M = 1.0                   # the pack tiles' cuts are joined on a 1 metre grid
SLIT_M = 20.0                  # a hole whose mean width is under this is a slit left along a pack tile's cut
DENSIFY_DEG = 0.1              # points added along longer edges before projecting, as a long straight edge bows
CRUMB_M = 5.0                  # a part whose mean width is under this is a crumb of a cut, not land
BORDER_REACH = 2.0             # a stretch of outline this many tolerances from a neighbour is land border
NO_LONG_RATIO = 1.2            # below this, neither tall nor wide
CHOICES = ("whole", "largest", "part", "group")   # "the largest part and the parts near it" went (P6-T30)


class Projection:
    """A Lambert azimuthal equal-area projection on the sphere, centred on (lat0, lon0): x east and y north in
    metres near the centre."""

    def __init__(self, lat0: float, lon0: float):
        self.lat0, self.lon0 = lat0, lon0
        self._s0, self._c0 = math.sin(math.radians(lat0)), math.cos(math.radians(lat0))

    def forward(self, lonlat: np.ndarray) -> np.ndarray:
        lon = np.radians(lonlat[:, 0] - self.lon0)
        lat = np.radians(lonlat[:, 1])
        sl, cl, cd = np.sin(lat), np.cos(lat), np.cos(lon)
        k = np.sqrt(2.0 / np.maximum(1.0 + self._s0 * sl + self._c0 * cl * cd, 1e-12))
        return np.column_stack([EARTH_R * k * cl * np.sin(lon), EARTH_R * k * (self._c0 * sl - self._s0 * cl * cd)])

    def inverse(self, x: float, y: float) -> tuple[float, float]:
        """(lat, lon) of a projected point."""
        rho = math.hypot(x, y)
        if rho < 1e-9:
            return self.lat0, self.lon0
        c = 2.0 * math.asin(min(1.0, rho / (2.0 * EARTH_R)))
        sc, cc = math.sin(c), math.cos(c)
        lat = math.asin(max(-1.0, min(1.0, cc * self._s0 + y * sc * self._c0 / rho)))
        lon = self.lon0 + math.degrees(math.atan2(x * sc, rho * self._c0 * cc - y * self._s0 * sc))
        return math.degrees(lat), (lon + 180.0) % 360.0 - 180.0

    def inverse_many(self, xy: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """(lat, lon) arrays of projected points, as inverse does for one."""
        x, y = xy[:, 0], xy[:, 1]
        rho = np.hypot(x, y)
        safe = np.where(rho < 1e-9, 1.0, rho)
        c = 2.0 * np.arcsin(np.minimum(1.0, rho / (2.0 * EARTH_R)))
        sc, cc = np.sin(c), np.cos(c)
        lat = np.arcsin(np.clip(cc * self._s0 + y * sc * self._c0 / safe, -1.0, 1.0))
        lon = self.lon0 + np.degrees(np.arctan2(x * sc, safe * self._c0 * cc - y * self._s0 * sc))
        lat = np.where(rho < 1e-9, math.radians(self.lat0), lat)
        lon = np.where(rho < 1e-9, self.lon0, lon)
        return np.degrees(lat), (lon + 180.0) % 360.0 - 180.0


def centre_of(geoms) -> tuple[float, float]:
    """The middle of shapes in longitude and latitude, as the mean of their points on the unit sphere, so shapes
    either side of the 180 degree line have their middle on it, not at 0 degrees."""
    import shapely

    xy = np.concatenate([shapely.get_coordinates(g) for g in geoms]) if len(geoms) else np.zeros((0, 2))
    if not len(xy):
        return 0.0, 0.0
    lon, lat = np.radians(xy[:, 0]), np.radians(xy[:, 1])
    v = np.array([np.mean(np.cos(lat) * np.cos(lon)), np.mean(np.cos(lat) * np.sin(lon)), np.mean(np.sin(lat))])
    norm = float(np.linalg.norm(v))
    if norm < 1e-12:
        return float(np.mean(xy[:, 1])), float(np.mean(xy[:, 0]))
    v /= norm
    return math.degrees(math.asin(v[2])), math.degrees(math.atan2(v[1], v[0]))


@dataclass
class Part:
    """One part of an area, in its projection: its number in the list of parts, largest first, from 1."""
    number: int
    area_km2: float
    lat: float
    lon: float
    geom: object = field(repr=False)
    name: str | None = None        # the island, region or county it is, when one is (P6-T30)


@dataclass
class Group:
    """A group of islands among an area's parts, such as the Inner Hebrides in Scotland (P6-T33): its number from 1,
    its name, every part in it (in groups inside it too), the groups just inside it, and the group it is in."""
    number: int
    name: str
    area_km2: float
    parts: list[int]
    children: list[int] = field(default_factory=list)
    parent: int | None = None
    id: str = ""                   # the group of islands' own feature, to find the parts beyond those named in it


@dataclass
class Shape:
    """An area's outline joined into parts, in an equal-area projection centred on it."""
    projection: Projection
    parts: list[Part]
    neighbours: object = None      # the neighbours' parts near it, projected, in a shapely STRtree; None when not known
    groups: list = field(default_factory=list)   # the groups of islands among the parts (P6-T33)
    neighbour_names: list = field(default_factory=list)   # whose each shape in neighbours is, for the drive (P6-T37)

    @property
    def area_km2(self) -> float:
        """The whole area, added up once for these parts: each share in the Show group's tree asks for it, which
        took 30 seconds for the United Kingdom's 9,890 parts when added up each time (P6-T35)."""
        held = self.__dict__.get("_area")
        if held is None or held[0] != len(self.parts):
            held = self.__dict__["_area"] = (len(self.parts), sum(p.area_km2 for p in self.parts))
        return held[1]


def prepare(geoms, neighbours=None, names=None) -> Shape:
    """The parts of an area from its outline as read (shapes in longitude and latitude, cut by the pack tiles), in
    its own projection, largest first. neighbours, when given, are the outlines of the areas beside it, of its own
    layer: an empty list says it has none, so all its outline is coast. names says whose each of neighbours is."""
    import shapely

    geoms = [g for g in geoms if g is not None and not g.is_empty]
    lat0, lon0 = centre_of(geoms)
    proj = Projection(lat0, lon0)
    flat = [_project(g, proj) for g in geoms if shapely.get_type_id(g) in (3, 6, 7)]
    polys = [_without_slits(p) for p in _join(flat)
             if shapely.get_type_id(p) == 3 and p.area > 0 and 2.0 * p.area / p.length >= CRUMB_M]
    polys.sort(key=lambda p: -p.area)
    parts = []
    for k, poly in enumerate(polys, 1):
        at = poly.representative_point() if k > 1 else poly.point_on_surface()
        lat, lon = proj.inverse(at.x, at.y)
        parts.append(Part(k, poly.area / 1e6, lat, lon, poly))
    near, near_names = None, []
    if neighbours is not None:
        # Only what lies near the area is kept, cut in longitude and latitude before it is projected, as a large
        # neighbour, such as Russia beside Norway, reaches round the globe. Never joined: only distances are taken.
        own = shapely.union_all([shapely.envelope(g) for g in geoms]).buffer(1.0).envelope if geoms else None
        flat_n = []
        for g, name in zip(neighbours, names if names is not None else [""] * len(neighbours)):
            if g is None or g.is_empty:
                continue
            g = shapely.clip_by_rect(g, *own.bounds) if own is not None else g
            if not g.is_empty:
                own_parts = [p for p in shapely.get_parts(_project(g, proj)) if shapely.get_type_id(p) == 3]
                flat_n.extend(own_parts)
                near_names.extend([name] * len(own_parts))
        near = shapely.STRtree(flat_n)
    return Shape(proj, parts, near, neighbour_names=near_names)


def _join(flat) -> list:
    """The pieces as read joined into whole polygons. Only the pieces that meet another are joined: an island
    wholly inside one pack tile is already whole, and joining it with the rest took most of the 13 seconds the
    United Kingdom's 20,000 pieces took (P6-T34). Each is snapped to GRID_M, as the join snaps."""
    import shapely

    pieces = np.array([p for g in flat for p in shapely.get_parts(g) if shapely.get_type_id(p) == 3], dtype=object)
    if not len(pieces):
        return []
    tree = shapely.STRtree(pieces)
    pairs = tree.query(pieces, predicate="dwithin", distance=4.0 * GRID_M)   # nearly touching, the snap joins
    meets = np.zeros(len(pieces), bool)
    meets[pairs[0][pairs[0] != pairs[1]]] = True

    def union(group):
        try:
            return shapely.union_all(group, grid_size=GRID_M)
        except shapely.errors.GEOSException:   # a slip in a shape as read: made valid first
            return shapely.union_all(shapely.make_valid(group), grid_size=GRID_M)

    out = list(shapely.get_parts(union(pieces[meets]))) if meets.any() else []
    for p in pieces[~meets]:
        try:
            out.extend(shapely.get_parts(shapely.set_precision(p, GRID_M)))
        except shapely.errors.GEOSException:
            out.extend(shapely.get_parts(union(np.array([p], dtype=object))))
    return out


def _project(geom, proj: Projection):
    """A shape in longitude and latitude in the projection, with points added along its longer edges first: a pack
    tile's edge is straight in longitude and latitude but bows when projected, which left a gap 480 kilometres long
    and up to 9 kilometres wide between Kansas's pieces."""
    import shapely

    try:
        geom = shapely.segmentize(geom, DENSIFY_DEG)
    except shapely.errors.GEOSException:   # a broken crumb, as a cut can leave: its parts that are whole
        geom = shapely.make_valid(geom)
        geom = shapely.segmentize(geom, DENSIFY_DEG) if not geom.is_empty else geom
    return shapely.transform(geom, proj.forward)


def _without_slits(poly):
    """A part with the slits the pack tiles' cuts can leave inside it taken out: holes under SLIT_M wide on
    average, such as one 480 kilometres long and a few metres wide across Kansas."""
    import shapely

    holes = [r for r in poly.interiors if 2.0 * abs(shapely.Polygon(r).area) / max(r.length, 1e-9) >= SLIT_M]
    return poly if len(holes) == len(poly.interiors) else shapely.Polygon(poly.exterior, holes)


def chosen_parts(shape: Shape, choice: str = "whole", part: int | None = None) -> list[Part]:
    """The parts chosen: the whole area, the largest part, or one part by its number. Shape mode draws, scans and
    measures these alone (P6-T30)."""
    if not shape.parts:
        return []
    if choice == "largest":
        return shape.parts[:1]
    if choice == "part":
        return [p for p in shape.parts if p.number == part] or shape.parts[:1]
    if choice == "group" and part is not None and 1 <= part <= len(shape.groups):
        inside = set(shape.groups[part - 1].parts)
        return [p for p in shape.parts if p.number in inside] or shape.parts[:1]
    return list(shape.parts)


def make_groups(parts: list[Part], found: dict, outside: set) -> list[Group]:
    """The groups of islands among the parts (P6-T33). found gives, for each part's number, the groups of islands at
    a point inside it, as (id, name, area in square kilometres). A group at the largest part's point, outside, such
    as the British Isles for Scotland, holds nearly everything and is left out, as is a group holding only one
    part. Each group's parent is the smallest larger group that every one of its parts is in."""
    members: dict = {}
    about: dict = {}
    for p in parts:
        for gid, name, area in found.get(p.number, ()):
            if gid in outside:
                continue
            members.setdefault(gid, []).append(p.number)
            about[gid] = (name, float(area or 0.0))
    kept = [gid for gid, nums in members.items() if len(nums) >= 2]
    # Two groups of the same parts, as the Hawaiian Islands and the Southeastern Hawaiian Islands are among the
    # main islands: only the wider, whose name is the one people know.
    same: dict = {}
    for gid in kept:
        key = frozenset(members[gid])
        if key not in same or about[gid][1] > about[same[key]][1]:
            same[key] = gid
    kept = list(same.values())
    share = {p.number: p.area_km2 for p in parts}
    kept.sort(key=lambda g: (-sum(share[n] for n in members[g]), about[g][0]))
    groups = [Group(number=k + 1, name=about[g][0], area_km2=sum(share[n] for n in members[g]),
                    parts=list(members[g]), id=str(g)) for k, g in enumerate(kept)]
    number = {g: k + 1 for k, g in enumerate(kept)}
    for gid, group in zip(kept, groups):
        size = len(members[gid])
        over = [o for o in kept if o != gid and len(members[o]) > size
                and set(members[gid]) <= set(members[o])]
        if over:
            parent = min(over, key=lambda o: len(members[o]))
            group.parent = number[parent]
            groups[number[parent] - 1].children.append(group.number)
    return groups


def box_of(shape: Shape, parts: list[Part]) -> tuple[float, float, float, float] | None:
    """The box (west, south, east, north) round parts, in longitude and latitude. Across the 180 degree line, west
    is greater than east (AD-17): the box is the shortest way round, leaving out the widest gap in longitude."""
    import shapely

    if not parts:
        return None
    xy = np.concatenate([shapely.get_coordinates(p.geom.exterior) for p in parts])
    lat, lon = shape.projection.inverse_many(xy)
    lons = np.unique(np.round(lon, 9))
    if len(lons) < 2:
        west = east = float(lons[0])
    else:
        gaps = np.diff(np.concatenate([lons, [lons[0] + 360.0]]))
        k = int(np.argmax(gaps))
        west, east = float(lons[(k + 1) % len(lons)]), float(lons[k])
    return west, float(lat.min()), east, float(lat.max())


@dataclass
class Measures:
    """The numbers of the measures and of the view, for the parts chosen. Lengths in metres, areas in square kilometres,
    bearings in degrees clockwise from north."""
    choice: str
    part: int | None
    parts_total: int
    parts: int
    area_km2: float
    tolerance_m: float
    long_m: float
    short_m: float
    ratio: float
    long_bearing: float            # the long side's direction, 0 to 180
    compact: float                 # Polsby-Popper
    solid: float                   # area over the convex hull's
    convex: float                  # the hull's perimeter over the simplified perimeter
    centre_lat: float = 0.0        # the rotated rectangle's middle (P6-T28: a turned view is fitted on it)
    centre_lon: float = 0.0
    width_m: float = 0.0           # east to west, and north to south, of the box with north at the top (P6-T68)
    height_m: float = 0.0
    slice_lines: list = field(default_factory=list)   # SLICES + 1 lines across it, each (lat, lon) points


def _slice_lines(corners, k: int, proj: "Projection", points: int = 9) -> list:
    """The lines that cut the rotated rectangle across its long side into SLICES, both ends with them
    (P6-T28). corners are its four corners, projected; the side from
    corner k to corner k + 1 is a long side. Each line has points along it, as a long line bows on the globe."""
    a, b = corners[k], corners[(k + 1) % 4]
    d, c = corners[(k + 3) % 4], corners[(k + 2) % 4]
    out = []
    for i in range(SLICES + 1):
        t = i / SLICES
        p, q = a + t * (b - a), d + t * (c - d)
        out.append([proj.inverse(*(p + u * (q - p))) for u in np.linspace(0.0, 1.0, points)])
    return out


MANY_PARTS = 200   # more parts than this are simplified each alone (P6-T34)


def _simplified_alone(geom, tolerance: float):
    """Many parts simplified each alone, as simplifying them together checks every part against every other: 4.5
    seconds for the United Kingdom's 20,000. Only parts that then overlap are joined (P6-T34)."""
    import shapely

    parts = shapely.simplify(np.array(shapely.get_parts(geom), dtype=object), tolerance, preserve_topology=True)
    parts = np.array([q for q in parts if shapely.get_type_id(q) == 3 and not q.is_empty], dtype=object)
    if len(parts) < 2:
        return parts[0] if len(parts) else shapely.Polygon()
    pairs = shapely.STRtree(parts).query(parts, predicate="intersects")
    meets = np.zeros(len(parts), bool)
    meets[pairs[0][pairs[0] != pairs[1]]] = True
    out = list(parts[~meets])
    if meets.any():
        try:
            out.extend(q for q in shapely.get_parts(shapely.union_all(parts[meets])) if shapely.get_type_id(q) == 3)
        except shapely.errors.GEOSException:
            out.extend(parts[meets])
    out = [q if q.is_valid else shapely.make_valid(q) for q in out]
    out = [g for q in out for g in shapely.get_parts(q) if shapely.get_type_id(g) == 3 and not g.is_empty]
    joined = shapely.multipolygons(out)
    return joined if joined.is_valid else shapely.make_valid(joined)


def _simplified(geom, tolerance: float):
    """The shape simplified to tolerance, keeping its topology. Some builds of GEOS (3.12.1, in Pyodide) fail on
    many parts taken together, as on Canada's 295 at a quarter of the tolerance, though each part alone is fine:
    then each part is simplified alone, and one that still fails is kept as it is."""
    import shapely

    if shapely.get_num_geometries(geom) > MANY_PARTS:
        return _simplified_alone(geom, tolerance)
    try:
        return shapely.simplify(geom, tolerance, preserve_topology=True)
    except shapely.errors.GEOSException:
        parts = []
        for part in shapely.get_parts(geom):
            try:
                parts.append(shapely.simplify(part, tolerance, preserve_topology=True))
            except shapely.errors.GEOSException:
                parts.append(part)
        polys = [q for q in parts if shapely.get_type_id(q) == 3 and not q.is_empty]
        if len(polys) < 2:
            return polys[0] if polys else shapely.Polygon()
        # Parts simplified alone can overlap, as an island moved onto the land beside it: joined there.
        try:
            out = shapely.union_all(polys)
        except shapely.errors.GEOSException:
            out = shapely.make_valid(shapely.multipolygons(polys))
        return shapely.multipolygons([q for q in shapely.get_parts(out) if shapely.get_type_id(q) == 3])


def _even_ring(ring, spacing: float) -> np.ndarray:
    """A ring's points re-spaced evenly, about spacing apart, closed (the first point again at the end)."""
    import shapely

    length = ring.length
    n = max(4, int(math.ceil(length / spacing)))
    at = shapely.line_interpolate_point(ring, np.linspace(0.0, length, n, endpoint=False))
    xy = shapely.get_coordinates(at)
    return np.vstack([xy, xy[:1]])


def _rings(geom, tolerance: float) -> list[np.ndarray]:
    """The outline simplified to tolerance, its points re-spaced evenly at tolerance; parts that shrink to
    nothing at that tolerance are left out."""
    import shapely

    simple = _simplified(geom, tolerance)
    out = []
    for poly in shapely.get_parts(simple):
        if shapely.get_type_id(poly) != 3 or poly.area < tolerance * tolerance:
            continue
        for ring in [poly.exterior, *poly.interiors]:
            if ring.length > 2 * tolerance:
                out.append(_even_ring(ring, tolerance))
    return out


def measure(shape: Shape, choice: str = "whole", part: int | None = None) -> Measures | None:
    """The measures of the parts chosen, or None when the area has no parts."""
    import shapely

    chosen = chosen_parts(shape, choice, part)
    if not chosen:
        return None
    geom = shapely.multipolygons([p.geom for p in chosen]) if len(chosen) > 1 else chosen[0].geom
    area = sum(p.geom.area for p in chosen)
    # 1. Tall or wide, and the rotated rectangle.
    bx0, by0, bx1, by1 = geom.bounds
    rect = shapely.oriented_envelope(geom)
    corners = shapely.get_coordinates(rect)[:4]
    edges = corners[1:4] - corners[0:3]
    sides = np.hypot(edges[:, 0], edges[:, 1])
    k = int(np.argmax(sides[:2]))
    long_m, short_m = float(sides[k]), float(sides[1 - k])
    dx, dy = edges[k]
    long_bearing = math.degrees(math.atan2(dx, dy)) % 180.0
    ratio = long_m / short_m if short_m > 0 else math.inf
    # The simplified outline, re-spaced evenly.
    tolerance = max(SIMPLIFY_SHARE * long_m, GRID_M)
    rings = _rings(geom, tolerance)
    perimeter = sum(float(np.hypot(*(xy[1:] - xy[:-1]).T).sum()) for xy in rings) or geom.length
    # 2. Shape and outline.
    hull = geom.convex_hull
    compact = 4.0 * math.pi * area / (perimeter * perimeter) if perimeter > 0 else 0.0
    solid = area / hull.area if hull.area > 0 else 1.0
    convex = min(1.0, hull.length / perimeter) if perimeter > 0 else 1.0   # over 1 for scattered parts
    centre = rect.centroid
    centre_lat, centre_lon = shape.projection.inverse(centre.x, centre.y)
    return Measures(choice=choice, part=chosen[0].number if choice == "part" else part if choice == "group" else None,
                    parts_total=len(shape.parts), parts=len(chosen), area_km2=area / 1e6, tolerance_m=tolerance,
                    long_m=long_m, short_m=short_m, ratio=ratio, long_bearing=long_bearing, compact=compact,
                    solid=solid, convex=convex, centre_lat=centre_lat, centre_lon=centre_lon,
                    width_m=float(bx1 - bx0), height_m=float(by1 - by0),
                    slice_lines=_slice_lines(corners, k, shape.projection))


# The words ---------------------------------------------------------------------------------------------------

def _t() -> dict:
    return templates()["shape"]


def _point(bearing: float, points: int = 16) -> str:
    return words_mod.point_text(formats.compass_point(bearing, points))


def _direction_words(bearing: float) -> str:
    """The long side's direction as both ways it runs, the northern end first: "north-west to south-east"."""
    north = bearing % 180.0
    north = north + 180.0 if north > 90.0 else north
    return say("shape.runs", one=_point(north), other=_point((north + 180.0) % 360.0))


def _times(ratio: float) -> str:
    return formats.spoken_number(ratio) if ratio < 9.95 else str(int(round(ratio)))


def _percent(share: float) -> str:
    return str(int(round(100.0 * share)))


def long_words(m: Measures) -> str:
    """Taller or wider, with north at the top (P6-T68)."""
    tall = m.height_m / m.width_m if m.width_m > 0 else math.inf
    wide = m.width_m / m.height_m if m.height_m > 0 else math.inf
    if max(tall, wide) < NO_LONG_RATIO:
        return say("shape.even")
    return say("shape.tall" if tall > wide else "shape.wide", times=_times(max(tall, wide)))


def _angle_words(bearing: float) -> str:
    """How far a line is turned from north to south, the shorter way: "46 degrees west of north"."""
    turned = round(bearing % 180.0)
    west = turned > 90
    turned = 180 - turned if west else turned
    if turned == 0:
        return say("shape.angle.none")
    return say("shape.angle." + ("one_" if turned == 1 else "") + ("west" if west else "east"), degrees=turned)


def upright_box(m: Measures) -> tuple[float, float, float]:
    """The optimised bounding box as (width, height, the height's bearing), its height the side that makes it tall
    or wide as the box with north at the top is (P6-T74): Micronesia, wider than it is tall, lies at 10 degrees and
    not 80."""
    if m.height_m >= m.width_m:
        return m.short_m, m.long_m, m.long_bearing
    return m.long_m, m.short_m, (m.long_bearing + 90.0) % 180.0


def character_words(m: Measures) -> str:
    """Shape and outline, in plain words: "Compact and blocky, with smooth borders."."""
    t = _t()["character"]
    if m.ratio >= 3.0:
        body = t["long_narrow"]
    elif m.compact >= 0.6 and m.solid >= 0.9:
        body = t["compact"]
    elif m.ratio >= 2.0:
        body = t["elongated"]
    elif m.solid < 0.5:
        body = t["sprawling"]
    elif m.ratio < 1.5:
        body = t["round"]
    else:
        body = t["fairly_compact"]
    if m.convex >= 0.9:
        edge = t["smooth"]
    elif m.convex >= 0.75:
        edge = t["ragged"]
    elif m.convex >= 0.5:
        edge = t["indented"]
    else:
        edge = t["very_indented"]
    text = say("shape.character.sentence", body=body, edge=edge)
    if m.solid < 0.85:
        text += " " + say("shape.character.solid", percent=_percent(m.solid))
    return text


def _two(x: float) -> str:
    return f"{x:.2f}"


def numbers(m: Measures, units: str = "metric") -> dict[str, list[str]]:
    """Each measure's numbers, a line each, for the panel, by the measure's key."""
    d = lambda metres: words_mod.distance_text(metres, units)   # noqa: E731
    n = lambda key, **values: say(f"shape.numbers.{key}", **values)   # noqa: E731
    box_w, box_h, bearing = upright_box(m)
    return {
        "long": [n("width", width=d(m.width_m)), n("height", height=d(m.height_m)),
                 # The smallest rectangle round it, turned to any angle (P6-T70).
                 n("box_angle", angle=_angle_words(bearing), runs=_direction_words(bearing)),
                 n("box_width", width=d(box_w)), n("box_height", height=d(box_h)),
                 # The same way round as the measure's own words, so never under 1 (P6-T75).
                 n("box_ratio_tall" if box_h >= box_w else "box_ratio_wide", ratio=_two(m.ratio))],
        "character": [n("compact", value=_two(m.compact)), n("solid", value=_two(m.solid)),
                      n("convex", value=_two(m.convex))],
    }


MEASURE_KEYS = ("long", "character")


def describe(m: Measures, units: str = "metric") -> list[dict]:
    """The two measures in order: {"key", "title", "words", "numbers"} each."""
    said = {"long": long_words(m), "character": character_words(m)}
    nums = numbers(m, units)
    titles = _t()["titles"]
    return [{"key": k, "title": titles[k], "words": said[k], "numbers": nums[k]} for k in MEASURE_KEYS]
