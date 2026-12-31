"""Geodesy on the WGS 84 ellipsoid (AD-7, architecture 5.2 and 7.1).

Every distance, bearing and step is worked out on the ellipsoid with
GeographicLib, which is pure Python, so the same code runs on the desktop and
in Pyodide. NumPy is used for the sums done over many points at once: areas,
the local projection and the rough distances used to rank candidates.

Longitudes: positions are given and returned in the range above -180 up to
180, except the points of a move's path, which carry on past the 180 degree
line so that neighbouring points are never 360 degrees apart (AD-17).
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from geographiclib.geodesic import Geodesic

WGS84 = Geodesic.WGS84
A_M = Geodesic.WGS84.a            # equatorial radius, metres
F = Geodesic.WGS84.f              # flattening
E2 = F * (2 - F)                  # first eccentricity squared
E = math.sqrt(E2)
R_MEAN_M = 6371008.8              # mean radius, for rough work only

# The most a path point may be from the next, so a path follows the Earth.
PATH_SPACING_M = 10_000.0
PATH_MAX_POINTS = 257


# Longitudes and distances ------------------------------------------------------------

def wrap_lon(lon: float) -> float:
    """Longitude in the range above -180 up to 180."""
    wrapped = ((lon + 180.0) % 360.0) - 180.0
    return 180.0 if wrapped == -180.0 else wrapped


def inverse(lat1: float, lon1: float, lat2: float, lon2: float) -> tuple[float, float, float]:
    """Distance in metres, the bearing at the start and the bearing on arrival.

    Bearings are degrees clockwise from north, from 0 up to 360.
    """
    g = WGS84.Inverse(lat1, lon1, lat2, lon2)
    return g["s12"], g["azi1"] % 360.0, g["azi2"] % 360.0


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """The shortest distance over the ellipsoid, in metres (INF-3)."""
    return WGS84.Inverse(lat1, lon1, lat2, lon2, Geodesic.DISTANCE)["s12"]


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """The bearing from point 1 to point 2 at point 1, clockwise from north."""
    return WGS84.Inverse(lat1, lon1, lat2, lon2, Geodesic.AZIMUTH)["azi1"] % 360.0


def rough_distances_m(lat: float, lon: float, lats, lons) -> np.ndarray:
    """Distances from one point to many, on the mean sphere, to within about
    half a percent. For ranking candidates quickly; the exact distance of the
    ones kept comes from distance_m."""
    p1 = math.radians(lat)
    p2 = np.radians(np.asarray(lats, dtype=np.float64))
    dl = np.radians(np.asarray(lons, dtype=np.float64) - lon)
    h = np.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 2 * R_MEAN_M * np.arcsin(np.minimum(1.0, np.sqrt(h)))


# Crossing points of one line with one border closer together than this are one crossing (P3-T32d). The two
# carriageways of a dual carriageway cross a border 20 to 60 metres apart (the M3 into Surrey, 19 metres), the
# tracks of a railway a few metres apart, and the carriageways of a motorway with a wide middle, such as the A11
# in Cambridgeshire, up to about 110 metres. Real separate crossings of the same border by the same line, as a
# road or river weaves over it, are hundreds of metres or kilometres apart, and two within 200 metres could not
# be told apart by stepping round the map anyway.
ONE_CROSSING_M = 200.0


def merge_close(points, within_m: float) -> list[tuple[float, float]]:
    """Points (latitude, longitude) with those closer than within_m to another of them made one, kept in their
    order (P3-T32d). A group is every point that can be reached from another of the group in steps shorter than
    within_m, so the tracks of a railway or a road along the border for a short way are one; it is kept as its
    point nearest the middle of the group, a real point on the line. Distances are on the mean sphere, which at a
    few hundred metres is well within a metre."""
    pts = [(float(p[0]), float(p[1])) for p in points]
    n = len(pts)
    if n < 2:
        return pts
    lats = np.array([p[0] for p in pts])
    lons = np.array([p[1] for p in pts])
    parent = list(range(n))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    reach = math.degrees(within_m / R_MEAN_M)   # no point further north or south than this is near enough
    order = np.argsort(lats, kind="stable")
    for a in range(n):
        i = int(order[a])
        b = a + 1
        while b < n and lats[order[b]] - lats[i] <= reach:
            b += 1
        if b > a + 1:
            others = order[a + 1:b]
            near = others[rough_distances_m(lats[i], lons[i], lats[others], lons[others]) < within_m]
            for j in near:
                ri, rj = root(i), root(int(j))
                if ri != rj:
                    parent[max(ri, rj)] = min(ri, rj)
    groups: dict[int, list[int]] = {}
    for i in range(n):
        groups.setdefault(root(i), []).append(i)
    out = []
    for first in sorted(groups):
        members = groups[first]
        if len(members) == 1:
            out.append(pts[first])
            continue
        mid_lat = float(lats[members].mean())
        dl = (lons[members] - lons[first] + 180.0) % 360.0 - 180.0   # about the first, across the 180 degree line
        mid_lon = float(lons[first] + dl.mean())
        dist = rough_distances_m(mid_lat, mid_lon, lats[members], lons[members])
        out.append(pts[members[int(np.argmin(dist))]])
    return out


def inverse_many(lat: float, lon: float, lats, lons) -> tuple[np.ndarray, np.ndarray]:
    """Distances in metres and bearings at the start, from one point to many, on the ellipsoid, as two arrays
    (P3-T20b). Vincenty's method over NumPy arrays, which agrees with GeographicLib to well under a millimetre
    and a millionth of a degree; the few pairs it cannot settle, nearly opposite sides of the Earth, are worked
    out by GeographicLib one by one. For lists of many items, such as Contains, where inverse one item at a
    time takes seconds. Bearings are degrees clockwise from north, from 0 up to 360."""
    lats = np.asarray(lats, dtype=np.float64)
    lons = np.asarray(lons, dtype=np.float64)
    b = A_M * (1.0 - F)
    u1 = math.atan((1.0 - F) * math.tan(math.radians(lat)))
    u2 = np.arctan((1.0 - F) * np.tan(np.radians(lats)))
    su1, cu1 = math.sin(u1), math.cos(u1)
    su2, cu2 = np.sin(u2), np.cos(u2)
    big_l = np.radians((lons - lon + 180.0) % 360.0 - 180.0)
    lam = big_l.copy()
    settled = np.zeros(lats.shape, dtype=bool)
    with np.errstate(invalid="ignore", divide="ignore"):
        for _ in range(200):
            sl, cl = np.sin(lam), np.cos(lam)
            sin_s = np.hypot(cu2 * sl, cu1 * su2 - su1 * cu2 * cl)
            cos_s = su1 * su2 + cu1 * cu2 * cl
            sigma = np.arctan2(sin_s, cos_s)
            sin_a = np.where(sin_s == 0.0, 0.0, cu1 * cu2 * sl / sin_s)
            cos2_a = 1.0 - sin_a * sin_a
            cos_2sm = np.where(cos2_a == 0.0, 0.0, cos_s - 2.0 * su1 * su2 / cos2_a)
            c = F / 16.0 * cos2_a * (4.0 + F * (4.0 - 3.0 * cos2_a))
            nxt = big_l + (1.0 - c) * F * sin_a * (sigma + c * sin_s * (cos_2sm + c * cos_s * (-1.0 + 2.0 * cos_2sm ** 2)))
            settled = np.abs(nxt - lam) < 1e-12
            lam = nxt
            if settled.all():
                break
        sl, cl = np.sin(lam), np.cos(lam)
        sin_s = np.hypot(cu2 * sl, cu1 * su2 - su1 * cu2 * cl)
        cos_s = su1 * su2 + cu1 * cu2 * cl
        sigma = np.arctan2(sin_s, cos_s)
        sin_a = np.where(sin_s == 0.0, 0.0, cu1 * cu2 * sl / sin_s)
        cos2_a = 1.0 - sin_a * sin_a
        cos_2sm = np.where(cos2_a == 0.0, 0.0, cos_s - 2.0 * su1 * su2 / cos2_a)
        uu = cos2_a * (A_M * A_M - b * b) / (b * b)
        big_a = 1.0 + uu / 16384.0 * (4096.0 + uu * (-768.0 + uu * (320.0 - 175.0 * uu)))
        big_b = uu / 1024.0 * (256.0 + uu * (-128.0 + uu * (74.0 - 47.0 * uu)))
        d_sigma = big_b * sin_s * (cos_2sm + big_b / 4.0 * (cos_s * (-1.0 + 2.0 * cos_2sm ** 2)
                                   - big_b / 6.0 * cos_2sm * (-3.0 + 4.0 * sin_s ** 2) * (-3.0 + 4.0 * cos_2sm ** 2)))
        dist = b * big_a * (sigma - d_sigma)
        bearing = np.degrees(np.arctan2(cu2 * sl, cu1 * su2 - su1 * cu2 * cl)) % 360.0
    for i in np.flatnonzero(~settled | ~np.isfinite(dist)).tolist():
        dist[i], bearing[i], _ = inverse(lat, lon, float(lats[i]), float(lons[i]))
    return dist, bearing


def meridian_to_pole_m(lat: float, north: bool) -> float:
    """The distance along the meridian from a latitude to the North or South Pole."""
    return WGS84.Inverse(lat, 0.0, 90.0 if north else -90.0, 0.0, Geodesic.DISTANCE)["s12"]


def parallel_radius_m(lat: float) -> float:
    """The radius of the line of latitude through lat, in metres."""
    phi = math.radians(lat)
    return A_M * math.cos(phi) / math.sqrt(1 - E2 * math.sin(phi) ** 2)


def box_size_m(bbox) -> tuple[float, float]:
    """A bounding box's width east to west and height north to south, in metres (DP312, P6-T11). The width is
    measured along the box's middle latitude, so it is not stretched towards the poles; the height along a
    meridian. A box across the 180 degree line has west greater than east (AD-17) and is measured the short way
    round, over the line."""
    west, south, east, north = (float(v) for v in bbox)
    span = east - west
    if span < 0:
        span += 360.0
    width = parallel_radius_m((south + north) / 2.0) * math.radians(span)
    height = WGS84.Inverse(south, 0.0, north, 0.0, Geodesic.DISTANCE)["s12"]
    return width, height


# Moving ------------------------------------------------------------------------------

@dataclass(frozen=True)
class Move:
    """Where a move went, the path it followed, and the heading on arrival.

    path holds (lat, lon) points from the start to the end, no more than
    PATH_SPACING_M apart, so it follows the curve of the Earth. Its
    longitudes carry on past the 180 degree line (see the module notes).
    """
    lat: float
    lon: float
    heading: float
    path: tuple[tuple[float, float], ...]


def _path_count(metres: float) -> int:
    # 1% spare: equal steps of latitude differ in length by up to about 1%.
    return min(PATH_MAX_POINTS, max(2, math.ceil(abs(metres) / (PATH_SPACING_M * 0.99)) + 1))


def step_meridian(lat: float, lon: float, metres: float) -> Move | None:
    """Move north (metres above 0) or south (below 0) along the meridian.

    A move that would reach or pass a pole is refused with None, so the caller
    can play the blocked sound (NAV-1).
    """
    north = metres > 0
    if metres == 0:
        return Move(lat, wrap_lon(lon), 0.0, ((lat, lon), (lat, lon)))
    if abs(metres) >= meridian_to_pole_m(lat, north):
        return None
    end = WGS84.Direct(lat, 0.0, 0.0 if north else 180.0, abs(metres), Geodesic.LATITUDE)["lat2"]
    # Every point on the meridian has its longitude, so evenly spaced latitudes
    # follow it exactly; only the end needs the ellipsoid's sums. This keeps a
    # long step well inside the 1 ms budget (architecture 10.1).
    n = _path_count(metres)
    path = tuple((lat + (end - lat) * i / (n - 1), lon) for i in range(n))
    return Move(end, wrap_lon(lon), 0.0 if north else 180.0, path)


def step_parallel(lat: float, lon: float, metres: float) -> Move | None:
    """Move east (metres above 0) or west (below 0) along the line of latitude.

    The change in longitude is the distance divided by the radius of that line
    of latitude (architecture 7.1). At a pole there is no line of latitude, so
    the move is refused with None.
    """
    radius = parallel_radius_m(lat)
    if radius < 1.0:
        return None
    dlon = math.degrees(metres / radius)
    n = _path_count(metres)
    path = tuple((lat, lon + dlon * i / (n - 1)) for i in range(n))
    return Move(lat, wrap_lon(lon + dlon), 90.0 if metres >= 0 else 270.0, path)


def _isometric_lat(lat: float) -> float:
    """The isometric latitude on the ellipsoid, in radians: along a line of constant bearing, longitude changes
    in proportion to it."""
    s = math.sin(math.radians(lat))
    return math.atanh(s) - E * math.atanh(E * s)


def step_diagonal(lat: float, lon: float, heading: float, metres: float) -> Move | None:
    """Move along the line of constant bearing in a diagonal heading: 45, 135, 225 or 315 (P6-T108, NAV-1).

    It keeps its bearing all the way, as step_meridian and step_parallel do, so a step north-east and then
    the same step south-west comes back to where it began. As with step_meridian, a move that would reach a
    pole is refused with None, and so is one starting at a pole.
    """
    h = math.radians(heading)
    up = metres * math.cos(h)   # how far of it is north, along the meridian; the bearing never changes
    if parallel_radius_m(lat) < 1.0 or abs(up) >= meridian_to_pole_m(lat, up > 0):
        return None
    end = WGS84.Direct(lat, 0.0, 0.0 if up > 0 else 180.0, abs(up), Geodesic.LATITUDE)["lat2"]
    if parallel_radius_m(end) < 1.0:
        return None
    n = _path_count(metres)
    start, slope = _isometric_lat(lat), math.tan(h)
    path = [(lat, lon)]
    for i in range(1, n):
        at = lat + (end - lat) * i / (n - 1)
        path.append((at, lon + math.degrees(slope * (_isometric_lat(at) - start))))
    return Move(path[-1][0], wrap_lon(path[-1][1]), heading, tuple(path))


def step_geodesic(lat: float, lon: float, heading: float, metres: float) -> Move:
    """Move along the shortest line on the ellipsoid in a heading (free facing).

    The heading on arrival is the direction of travel at the end (NAV-3).
    The line may pass over a pole.
    """
    line = WGS84.DirectLine(lat, lon, heading, metres, Geodesic.STANDARD | Geodesic.LONG_UNROLL)
    n = _path_count(metres)
    path = []
    for i in range(n):
        p = line.Position(metres * i / (n - 1), Geodesic.STANDARD | Geodesic.LONG_UNROLL)
        path.append((p["lat2"], p["lon2"]))
    end = line.Position(metres, Geodesic.STANDARD | Geodesic.LONG_UNROLL)
    return Move(end["lat2"], wrap_lon(end["lon2"]), end["azi2"] % 360.0, tuple(path))


def step_heading(lat: float, lon: float, heading: float, metres: float) -> Move:
    """Move along the shortest line on the ellipsoid in a heading, as step_geodesic,
    but along a meridian (heading 0 or 180) the quick sums of step_meridian are used
    when the move does not reach a pole. Over a pole, the location comes out on the
    meridian 180 degrees away, heading the other way (NAV-3)."""
    if heading in (0.0, 180.0) and metres > 0:
        north = heading == 0.0
        if metres < meridian_to_pole_m(lat, north) and abs(lat) < 90.0:
            move = step_meridian(lat, lon, metres if north else -metres)
            if move is not None:
                return move
    return step_geodesic(lat, lon, heading, metres)


def pole_crossed(path) -> str | None:
    """"north" or "south" when a move's path went over a pole, else None.

    A path's longitudes are unrolled, so they change smoothly, except where the
    path goes over a pole, where they change by about 180 degrees between two
    neighbouring points. Passing a few kilometres from a pole, closer than the
    path's spacing, counts as going over it: the heading turns round just the same.
    """
    for (lat1, lon1), (lat2, lon2) in zip(path[:-1], path[1:]):
        if abs(lon2 - lon1) > 90.0:
            return "north" if lat1 + lat2 > 0 else "south"
    return None


# Boxes and centres across the 180 degree line ----------------------------------------

LINE_TOLERANCE = 1e-7  # degrees


@dataclass(frozen=True)
class WrapBox:
    """A bounding box whose west edge may be east of its east edge, when the
    box crosses the 180 degree line (AD-17)."""
    west: float
    south: float
    east: float
    north: float
    width: float  # degrees of longitude covered; 360 for a shape round a pole

    @property
    def crosses(self) -> bool:
        return self.west > self.east

    @property
    def round_the_world(self) -> bool:
        return self.width >= 359.999

    def contains_lon(self, lon: float) -> bool:
        lon = wrap_lon(lon)
        if self.round_the_world:
            return True
        if self.crosses:
            return lon >= self.west - LINE_TOLERANCE or lon <= self.east + LINE_TOLERANCE
        return self.west - LINE_TOLERANCE <= lon <= self.east + LINE_TOLERANCE


def wrap_box(spans, south: float, north: float) -> WrapBox:
    """The smallest box covering some spans of longitude, each (west, east)
    with west no greater than east, allowed to cross the 180 degree line.

    The spans are merged and the widest stretch of longitude with no span is
    left outside the box. Shapes that cross the line are stored split at it,
    so their parts give spans on both sides.
    """
    merged: list[list[float]] = []
    for w, e in sorted(spans):
        if merged and w <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([w, e])
    if not merged:
        return WrapBox(0.0, 0.0, 0.0, 0.0, 0.0)
    gaps = [(merged[i + 1][0] - merged[i][1], merged[i][1], merged[i + 1][0]) for i in range(len(merged) - 1)]
    gaps.append((merged[0][0] + 360.0 - merged[-1][1], merged[-1][1], merged[0][0]))
    size, gap_start, gap_end = max(gaps)
    if size <= LINE_TOLERANCE:
        return WrapBox(-180.0, south, 180.0, north, 360.0)
    return WrapBox(gap_end, south, gap_start, north, 360.0 - size)


def box_centre(box: WrapBox) -> tuple[float, float]:
    """The middle of a box as (lat, lon), across the 180 degree line.

    A box round the world is a shape round a pole, such as Antarctica, so its
    centre is that pole (architecture 6.13).
    """
    if box.round_the_world:
        if box.south <= -89.0:
            return -90.0, 0.0
        if box.north >= 89.0:
            return 90.0, 0.0
        return (box.south + box.north) / 2, 0.0
    east = box.east + 360.0 if box.crosses else box.east
    return (box.south + box.north) / 2, wrap_lon((box.west + east) / 2)


# Areas on the ellipsoid --------------------------------------------------------------

def _q(sin_phi):
    return (1 - E2) * (sin_phi / (1 - E2 * sin_phi ** 2)
                       - (1 / (2 * E)) * np.log((1 - E * sin_phi) / (1 + E * sin_phi)))


Q_POLE = float(_q(np.float64(1.0)))
R_AUTHALIC_M = A_M * math.sqrt(Q_POLE / 2)


def authalic_lat(lat_deg):
    """The authalic latitude in degrees: it maps the ellipsoid onto a sphere of
    radius R_AUTHALIC_M with every area kept."""
    ratio = np.clip(_q(np.sin(np.radians(lat_deg))) / Q_POLE, -1.0, 1.0)
    return np.degrees(np.arcsin(ratio))


def laea(lon, lat, lon0, lat0, radius: float = R_AUTHALIC_M):
    """Lambert azimuthal equal-area projection on a sphere, centred on
    (lat0, lon0). Give authalic latitudes to keep areas on the ellipsoid."""
    lam, phi = np.radians(np.asarray(lon) - lon0), np.radians(lat)
    phi0 = np.radians(lat0)
    denom = 1 + np.sin(phi0) * np.sin(phi) + np.cos(phi0) * np.cos(phi) * np.cos(lam)
    k = np.sqrt(2 / np.maximum(denom, 1e-12))
    x = radius * k * np.cos(phi) * np.sin(lam)
    y = radius * k * (np.cos(phi0) * np.sin(phi) - np.sin(phi0) * np.cos(phi) * np.cos(lam))
    return x, y


def densify(lon, lat, max_deg: float = 0.25):
    """A closed or open line with extra points, so no edge is longer than
    max_deg degrees. Long edges along a meridian or a line of latitude then
    follow the Earth."""
    lon = np.asarray(lon, dtype=np.float64)
    lat = np.asarray(lat, dtype=np.float64)
    if len(lon) < 2:
        return lon, lat
    span = np.maximum(np.abs(np.diff(lon)), np.abs(np.diff(lat)))
    pieces = np.maximum(1, np.ceil(span / max_deg)).astype(np.intp)
    start = np.repeat(np.arange(len(pieces), dtype=np.intp), pieces)
    first = np.repeat(np.cumsum(pieces) - pieces, pieces)
    t = (np.arange(len(start), dtype=np.intp) - first) / np.repeat(pieces, pieces)
    out_lon = np.append(lon[start] + (lon[start + 1] - lon[start]) * t, lon[-1])
    out_lat = np.append(lat[start] + (lat[start + 1] - lat[start]) * t, lat[-1])
    return out_lon, out_lat


def ring_area_m2(lon, lat, centre: tuple[float, float] | None = None) -> float:
    """The area inside one ring, in square metres, on the ellipsoid.

    The ring is densified, its latitudes made authalic, and it is projected
    with the equal-area projection centred on the ring (or on centre, given
    as (lat, lon)). Holes are measured as rings of their own and taken away
    by the caller. The ring must not cross the 180 degree line, which is how
    packs store shapes (AD-17).
    """
    lon, lat = densify(lon, lat)
    if len(lon) < 3:
        return 0.0
    if centre is None:
        lat0, lon0 = float(np.mean(lat)), float((np.min(lon) + np.max(lon)) / 2)
    else:
        lat0, lon0 = centre
    x, y = laea(lon, authalic_lat(lat), lon0, float(authalic_lat(np.float64(lat0))))
    return float(abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2)


# A local projection for quick nearest-point work ---------------------------------------

class LocalProjection:
    """Metres east and north of a centre point, for quick work near it (P1-T5).

    It scales longitude and latitude by the ellipsoid's radii of curvature at
    the centre, so it is within about 0.1% for a few tens of kilometres and
    good enough for choosing the nearest of nearby things. Longitudes are
    taken the short way round, across the 180 degree line. Exact distances
    still come from distance_m.
    """

    def __init__(self, lat: float, lon: float):
        self.lat0 = lat
        self.lon0 = lon
        phi = math.radians(lat)
        w = math.sqrt(1 - E2 * math.sin(phi) ** 2)
        self.m_per_deg_lat = math.radians(1) * A_M * (1 - E2) / w ** 3
        self.m_per_deg_lon = math.radians(1) * A_M * math.cos(phi) / w

    def forward(self, lat, lon):
        """(x, y) in metres east and north of the centre, for arrays or numbers."""
        dlon = (np.asarray(lon, dtype=np.float64) - self.lon0 + 180.0) % 360.0 - 180.0
        dlat = np.asarray(lat, dtype=np.float64) - self.lat0
        return dlon * self.m_per_deg_lon, dlat * self.m_per_deg_lat

    def inverse(self, x, y):
        """(lat, lon) for metres east and north of the centre."""
        lat = self.lat0 + np.asarray(y, dtype=np.float64) / self.m_per_deg_lat
        lon = self.lon0 + np.asarray(x, dtype=np.float64) / self.m_per_deg_lon
        return lat, (lon + 180.0) % 360.0 - 180.0
