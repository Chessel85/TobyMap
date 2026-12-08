"""Network mode's work with the store (P5-T2c onwards; NAV-5, NAV-11, NAV-12; user experience description 5.5).

The world model keeps where you are in network mode as plain data (mapcore/world/network.py); this module asks the
store's network (mapcore/store/network.py) the questions network mode needs, and the session says the answers.

P5-T2c, entering:

* entry() finds the line you can enter on: the current feature must be a line of a network, and you must be on it,
  within ON_LINE_M, as Enter on it in the Information panel leaves you (DP274). Which network is the kind of line it
  is (DP275): a road, path, railway or waterway is found by its feature; an area's border by the area, among the
  borders of its own layer; the coast by the land or sea either side.
* Within AT_JUNCTION_M of a junction where there is a choice, you are at the junction; elsewhere you are part way
  along the link, facing towards the nearer junction.
* ahead() follows a link the way you face to the next junction with a choice, passing through bends, name change
  points and junctions where only two links show, as travel will (P5-T2h), and carrying on into another pack where
  the network goes on there (design 7).

P5-T2d, getting on from the Information panel: Enter on a line, an area's "Its border" in Bordering, or a stretch of
coast moves you onto the network's own line with entry() and a wider reach, SNAP_M, as the map's drawing can be a little
off it. In network mode, Enter on another line of the same network keeps you in it (entry's only, DP283).

On roads, only the roads a car can use show unless you start on a path or a service road, when every link shows
(DP275). The setting "In network mode, include paths with roads" is not built yet, so it is off.

P5-T2e, the choices at a junction: its links that show, in their clockwise order, the way you came among them
(said as "Back"); arrival_choice() is Up's choice on arrival (DP282); next_choice() is Right and Left going round.

Only the standard library and the store, so it runs in Pyodide.
"""
from __future__ import annotations

from dataclasses import dataclass

from mapcore.store.network import Junction, Link, LinkEnd, OnLink
from mapcore.world.network import same_link

ON_LINE_M = 20.0       # how near the line you must be to enter on it: Enter in the Information panel puts you on it
SNAP_M = 500.0         # Enter in the Information panel moves you onto the network's own line this near (P5-T2d)
AT_JUNCTION_M = 2.0    # this near a junction with a choice, you are at it
WALK_LIMIT = 200       # links passed through on the way to the next junction, at most (a ring with no choice ends)
CHOICE_AHEAD_DEG = 30.0   # on arrival, a link this near straight ahead is Up's choice when none has the name (DP282)
LONG_LINK_M = 1000.0      # a link this long says the place it reaches, if not the place you are in (P5-T2g)


@dataclass(frozen=True)
class Entry:
    """Where network mode can start: on a link of a network type, and the classes of link that show (None: all)."""
    network_type: str
    on: OnLink
    classes: tuple[str, ...] | None


@dataclass(frozen=True)
class Ahead:
    """The next junction with a choice the way you face, how far it is, and the link you reach it along. junction
    is None where the network stops with nothing beyond, such as at a damaged record."""
    junction: Junction | None
    distance_m: float
    by: Link
    forwards: bool          # whether you reach it going forwards along by


def _accepts(network_type: str, feature) -> callable:
    """Whether a link belongs to the feature, for a network type: a border by either area, the coast by the land or
    sea either side, any other line by its own feature."""
    fid = feature.id
    if network_type.startswith("borders-") or network_type == "coast":
        return lambda k: fid in (k.left, k.right)
    return lambda k: k.feature == fid


def entry(nets, feature, lat: float, lon: float, area: bool, within_m: float = ON_LINE_M, only: str | None = None,
          coast: bool = False) -> Entry | None:
    """The line to enter network mode on, at (lat, lon), for the current feature; None when it is not a line of a
    network there or you are not on it. area says the feature is an area, which can be entered only on its border
    (or its coast): a border among the borders of its own layer, the coast only where no border is.

    within_m is how near the line must be: Enter in the Information panel asks with a wider reach to put you on the
    network's own line (P5-T2d). only keeps one network type, as Enter on a line of the network you are in keeps
    you in network mode (DP283). coast says the coast was chosen, by Enter on a stretch of coast in Bordering
    (P5-T2d): only the coast, any land's, as the coast's land is the most detailed area there, not the one chosen."""
    found: list[tuple[int, float, str, OnLink]] = []
    for t in nets.types_at(lat, lon):
        if (only is not None and t != only) or (coast and t != "coast"):
            continue
        if coast:
            on = nets.nearest(lat, lon, t, within_m=within_m)
            if on is not None:
                found.append((0, on.away_m, t, on))
            continue
        if t.startswith("borders-"):
            if not area or t[len("borders-"):] != feature.layer:
                continue
            rank = 0
        elif t == "coast":
            rank = 1
        elif area:
            continue
        else:
            rank = 0
        on = nets.nearest(lat, lon, t, within_m=within_m, accept=_accepts(t, feature))
        if on is not None:
            found.append((rank, on.away_m, t, on))
    if not found:
        return None
    _rank, _away, t, on = min(found, key=lambda f: (f[0], f[1]))
    classes = None
    if t == "roads" and on.link.link_class == "road":
        classes = ("road",)
    return Entry(t, on, classes)


def shows(link: Link, classes) -> bool:
    return classes is None or link.link_class in classes


def ends_shown(junction: Junction, classes) -> list[LinkEnd]:
    """A junction's links that show, in their order."""
    return [e for e in junction.ends if shows(e.link, classes)]


def is_choice(junction: Junction, classes) -> bool:
    """Whether travel stops at a junction: anything but a place where only two links show, such as a bend between
    two roads or a name change point (design 2.1). A roundabout is always a stop."""
    return junction.kind == "roundabout" or len(ends_shown(junction, classes)) != 2


def end_of(junction: Junction, link: Link, at_start: bool) -> LinkEnd | None:
    """The junction's end of a link: the one that starts there (at_start) or finishes there."""
    for e in junction.ends:
        if e.at_start == at_start and same_link(e.link.id, link.id):
            return e
    return None


def ahead(nets, link: Link, along_m: float, forwards: bool, classes) -> Ahead:
    """Follow a link from a point along it, the way given, to the next junction with a choice (see the module)."""
    distance = 0.0
    seen: set = set()
    for _ in range(WALK_LIMIT):
        nxt = nets.next_along(link, along_m, forwards)
        distance += nxt.distance_m
        junction = nets.junction(nxt.junction)
        if junction is None:
            return Ahead(None, distance, link, forwards)
        joined = nets.join(junction, link)
        if joined is not None and joined.on is not None:   # carries on part way along a link in another pack
            link, along_m, forwards = joined.on.link, joined.on.along_m, joined.forwards
            continue
        if joined is not None and joined.junction is not None:
            junction = joined.junction
        key = (junction.id.pack, junction.id.network_type, junction.id.number)
        if is_choice(junction, classes) or key in seen:
            return Ahead(junction, distance, link, forwards)
        seen.add(key)
        came = end_of(junction, link, not forwards)
        others = [e for e in ends_shown(junction, classes) if e is not came]
        if came is None or len(others) != 1:
            return Ahead(junction, distance, link, forwards)
        out = others[0]
        link, forwards = out.link, out.at_start
        along_m = 0.0 if forwards else out.link.length_m
    return Ahead(None, distance, link, forwards)


def _off(a: float, b: float) -> float:
    """How far apart two bearings are, 0 to 180 degrees."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def _line_name(link: Link) -> str | None:
    """The name a road is followed by: its name, else its number; None for an unnamed link."""
    return link.name or link.ref or None


def end_of_way(junction: Junction, way) -> LinkEnd | None:
    """The junction's end that a Way (mapcore/world/network.py) names."""
    if way is None:
        return None
    for e in junction.ends:
        if e.at_start == way.at_start and same_link(e.link.id, way.link):
            return e
    return None


def arrival_choice(junction: Junction, came: LinkEnd | None, arrival: float, classes) -> LinkEnd | None:
    """Up's choice on arrival at a junction (DP282, user experience description 5.5), in order: the link with the
    same name as the one you came along, wherever it goes, even round a sharp turn; else the link nearest straight
    ahead, if one is within CHOICE_AHEAD_DEG of it; else none, and Up is blocked until you choose. Where two links
    have the name, the one nearer ahead. The way you came is never the choice."""
    others = [e for e in ends_shown(junction, classes) if e is not came]
    if not others:
        return None
    name = _line_name(came.link) if came is not None else None
    if name is not None:
        same = [e for e in others if _line_name(e.link) == name]
        if same:
            return min(same, key=lambda e: _off(e.bearing, arrival))
    best = min(others, key=lambda e: _off(e.bearing, arrival))
    return best if _off(best.bearing, arrival) <= CHOICE_AHEAD_DEG else None


def next_choice(junction: Junction, chosen: LinkEnd | None, heading: float, clockwise: bool, classes) -> LinkEnd | None:
    """Right (clockwise) or Left (anticlockwise) round a junction's links that show, the way you came among them,
    and round again after the last. From the chosen link, the next in the junction's order; with none chosen, the
    first link round from the way you face. None where no link shows."""
    ends = ends_shown(junction, classes)
    if not ends:
        return None
    at = [i for i, e in enumerate(ends) if e is chosen]
    if at:
        return ends[(at[0] + (1 if clockwise else -1)) % len(ends)]
    # Nothing chosen: the nearest link round from the way you face, never the one straight on it.
    def turn(e: LinkEnd) -> float:
        d = (e.bearing - heading) % 360.0 if clockwise else (heading - e.bearing) % 360.0
        return d if d > 1e-6 else 360.0
    return min(ends, key=turn)


def junction_here(nets, on: OnLink, classes) -> tuple[Junction, LinkEnd] | None:
    """The junction with a choice you are at, within AT_JUNCTION_M of an end of the link you are on, with the
    link's end there; None part way along it."""
    link = on.link
    for at_start, along in ((True, 0.0), (False, link.length_m)):
        if abs(on.along_m - along) > AT_JUNCTION_M:
            continue
        junction = nets.junction(link.start if at_start else link.end)
        if junction is not None and is_choice(junction, classes):
            end = end_of(junction, link, at_start)
            if end is not None:
                return junction, end
    return None
