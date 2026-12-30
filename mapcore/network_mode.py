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

P5-T2d, getting on from the Information panel: Enter on a line, an area's "Nearest point" in Bordering, or a stretch of
coast moves you onto the network's own line with entry() and a wider reach, SNAP_M, as the map's drawing can be a little
off it. In network mode, Enter on another line of the same network keeps you in it (entry's only, DP283).

On roads, only the roads a car can use show unless you start on a path or a service road, when every link shows
(DP275). The setting "In network mode, include paths with roads" is not built yet, so it is off.

P5-T2e, the choices at a junction: its links that show, in their clockwise order, the way you came among them
(said as "Back"); arrival_choice() is Up's choice on arrival (DP282); next_choice() is Right and Left going round.

P5-T2h, travelling: travel() goes along the network as ahead() follows it, to the next junction with a choice, or
part way at the step distance when the setting "Respect step distance on networks" is on (DP284), keeping the real
shape travelled for the search for what you passed; on arrival you face the last stretch of the real line.

P5-T2l, borders (DP275, DP279): you go round the area you chose, keeping it on the same side. sides() gives the areas
on your left and right going along a link; kept() follows the area you go round, and its side, onto a link, so a third
border at a tripoint takes you off round the area on the same side of it; round_end() is the way on round the area at
a junction, Up's choice there. On a border every place where the areas either side change stops travel, a sea's name
change too, as what is said there is the area on the other side.

P5-T2m, roundabouts and dual carriageways (DP267, DP268; design 5.1 to 5.3): choices() is a junction's links that show,
with the two carriageways of a dual carriageway leaving the same way offered once, as one road: the way you came if it
is one of them, else the carriageway that leads away with the traffic (one-way rules are not kept, so either could be
travelled). So the place where a single road splits into the pair is passed through, as a name change point is, and
Left and Right never offer the road twice. A roundabout's exits are in the order the traffic goes, so exit_number()
counts them from the one after the way you came in. is_staggered() says whether a merged junction is a staggered
crossroads: two or more junctions on one road, not a road crossing a dual carriageway. other_carriageway() is where
turning round on one carriageway of a pair puts you: on the other, going with its traffic (P5-T13at).

P5-T2n, the edge of the street detail (DP271, design 7): travel passes from a regional pack's edge point into the pack
that carries the line on (Networks.join), and travel along a less detailed pack's link, such as the world pack's main
road, joins the regional pack's road where its coverage begins (Networks.into_detail), not at the next junction.
detail_ends() says whether an edge point where no pack carries the line on has a less detailed pack beyond, so the
session says "End of the street detail. Only main roads beyond here." there, not a dead end.

Only the standard library and the store, so it runs in Pyodide.
"""
from __future__ import annotations

from dataclasses import dataclass

from mapcore.geo import geodesy
from mapcore.store.network import Junction, Link, LinkEnd, OnLink
from mapcore.world.network import same_link

ON_LINE_M = 20.0       # how near the line you must be to enter on it: Enter in the Information panel puts you on it
SNAP_M = 500.0         # Enter in the Information panel moves you onto the network's own line this near (P5-T2d)
AT_JUNCTION_M = 2.0    # this near a junction with a choice, you are at it
WALK_LIMIT = 200       # links passed through on the way to the next junction, at most (a ring with no choice ends)
CHOICE_AHEAD_DEG = 30.0   # on arrival, a link this near straight ahead is Up's choice when none has the name (DP282)
PAIR_SAME_WAY_DEG = 60.0  # the two carriageways of a pair leaving a junction this near the same way are one choice
ROUNDABOUTS = ("roundabout", "mini roundabout")   # junction kinds whose links are in the order the traffic goes
LONG_LINK_M = 1000.0      # a link this long says the place it reaches, if not the place you are in (P5-T2g)
ON_ROAD_M = 2.0           # a stop point this near its link's line is on the road, so on neither side (P5-T13k)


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


def _with_traffic(end: LinkEnd) -> bool:
    """Whether leaving a junction along a one-way link goes the way the traffic goes."""
    return end.link.one_way is not None and (end.link.one_way == "forwards") == end.at_start


def _twin(end: LinkEnd, ends: list[LinkEnd]) -> LinkEnd | None:
    """The other carriageway of end's pair, leaving the junction the same way as it, among ends; None if none.

    The build gives each carriageway its best partner, which need not name it back, as the two are cut into links
    at different places: where Thomas Lewis Way splits, one carriageway names the other, but the other names a link
    further along (P5-T13c). So either naming the other is a pair; and two carriageways of one road, both paired,
    one leading away with the traffic and one against it, are a pair though each names another link."""
    if not end.link.partner:
        return None
    for f in ends:
        if f is end or f.link.id.pack != end.link.id.pack or _off(f.bearing, end.bearing) > PAIR_SAME_WAY_DEG:
            continue
        if f.link.id.number == end.link.partner or f.link.partner == end.link.id.number:
            return f
    for f in ends:
        if f is not end and f.link.id.pack == end.link.id.pack and f.link.partner \
                and _off(f.bearing, end.bearing) <= PAIR_SAME_WAY_DEG and _split_pair(end, f):
            return f
    return None


OTHER_CARRIAGEWAY_M = 100.0   # the other carriageway of a pair is looked for this near when you turn round (P5-T13at)


def other_carriageway(nets, link: Link, along_m: float, towards_end: bool,
                      within_m: float = OTHER_CARRIAGEWAY_M) -> tuple[OnLink, bool] | None:
    """Where to be after turning round part way along one carriageway of a dual carriageway or motorway (P5-T13at):
    the nearest point on the other carriageway, and whether to go towards its end, which is the way its traffic goes.
    None where you would already go with the traffic along link, or there is no other carriageway nearby, as on a
    one-way street, so you stay on link.

    The other carriageway is one way, its traffic going within PAIR_SAME_WAY_DEG of the way you now face, and either
    the build named the two as partners or it is the same road: the same number, or with none the same name, and the
    same class. The partner number alone is not enough, as the two are cut into links at different places, so the
    partner may not reach where you are. Each carriageway keeps its own one-way direction from the map, so this is
    the same where traffic keeps left or right."""
    if link.one_way is None or (link.one_way == "forwards") == towards_end:
        return None
    lat, lon = link.point_at(along_m)
    heading = link.bearing_at(along_m, towards_end)
    slip = getattr(link, "slip", False)

    def accept(c: Link) -> bool:
        if c is None or c.id.number == link.id.number or c.one_way is None or getattr(c, "slip", False) != slip:
            return False
        paired = (link.partner and c.id.number == link.partner) or c.partner == link.id.number
        same = c.link_class == link.link_class and (c.ref == link.ref if link.ref else bool(link.name)
                                                    and c.name == link.name)
        if not (paired or same):
            return False
        along, _away = c.locate(lat, lon)
        return _off(c.bearing_at(along, c.one_way == "forwards"), heading) <= PAIR_SAME_WAY_DEG

    on = nets.nearest(lat, lon, link.id.network_type, within_m=within_m, pack=link.id.pack, accept=accept)
    return None if on is None else (on, on.link.one_way == "forwards")


def _split_pair(a: LinkEnd, b: LinkEnd) -> bool:
    """Whether two links leaving a junction could be one road split by a traffic island: the same name, both one
    way, one leading away with the traffic and one against it."""
    la, lb = a.link, b.link
    if getattr(la, "slip", False) != getattr(lb, "slip", False):   # a slip road is not an arm of its motorway
        return False
    return bool(la.name or la.ref) and (la.name, la.ref, la.link_class) == (lb.name, lb.ref, lb.link_class) \
        and la.one_way is not None and lb.one_way is not None and _with_traffic(a) != _with_traffic(b)


def _split_arms(ends: list[LinkEnd], roundabout: bool) -> dict[int, LinkEnd]:
    """A road that meets a junction as two one-way arms split by a traffic island, one in and one out (P5-T13b):
    two links of the same name, one leading away with the traffic and one against it, that go to the same junction,
    as where Mousehole Lane's arms join again 40 metres from its roundabout; at a roundabout also two such links next
    to each other round it, as its arms may not join again. Each arm, by its id(), to the other; an arm is in one
    pair at most, paired in the junction's order."""
    out: dict[int, LinkEnd] = {}
    n = len(ends)
    if n < 3:
        return out
    for i in range(n):
        a = ends[i]
        if id(a) in out or a.link.one_way is None:
            continue
        for j in range(1, n):
            b = ends[(i + j) % n]
            if id(b) in out or b is a or not _split_pair(a, b):
                continue
            if b.far == a.far or (roundabout and j in (1, n - 1)):
                out[id(a)], out[id(b)] = b, a
                break
    return out


def is_split_arm(junction: Junction, end: LinkEnd, classes) -> bool:
    """Whether a link leaving a junction is one arm of a road split by a traffic island (P5-T13b), so it is said as
    the road, not as a one-way street: the arm is one way only for its few metres."""
    if end.link.one_way is None:
        return False
    ends = ends_shown(junction, classes)
    split = _split_arms(ends, is_roundabout(junction))
    return any(id(e) in split for e in ends if e.at_start == end.at_start and same_link(e.link.id, end.link.id))


def choices(junction: Junction, classes, came: LinkEnd | None = None) -> list[LinkEnd]:
    """A junction's links that show, in their order, with the two carriageways of a dual carriageway that leave it
    the same way offered once (design 5.2, P5-T2m): the way you came, if it is one of them; else the one leading
    away with the traffic; else, as for a railway's two tracks, the first in the junction's order. A road split
    into an arm in and an arm out by a traffic island is offered once the same way (_split_arms(), P5-T13b), so
    where its arms join again is passed through."""
    ends = ends_shown(junction, classes)
    split = _split_arms(ends, is_roundabout(junction))
    out = []
    for i, e in enumerate(ends):
        twin = _twin(e, ends) or split.get(id(e))
        if twin is not None:
            if came is not None and (came is e or came is twin):
                keep = came
            elif _with_traffic(e) != _with_traffic(twin):
                keep = e if _with_traffic(e) else twin
            else:
                keep = e if i < ends.index(twin) else twin
            if keep is not e:
                continue
        out.append(e)
    return out


def divides(junction: Junction, classes) -> LinkEnd | None:
    """Where a river divides (P5-T13n): every link there flows, one flows in and two or more flow away, as where
    the Upper Carrier leaves the River Test. The build's confluences are where rivers join, so a divide is told
    from the links' own directions of flow. Gives the link flowing in; None anywhere else."""
    ends = ends_shown(junction, classes)
    if len(ends) < 3 or not all(e.link.flows for e in ends):
        return None
    into = [e for e in ends if not e.at_start]
    return into[0] if len(into) == 1 else None


def is_roundabout(junction: Junction) -> bool:
    return junction.kind in ROUNDABOUTS


# Junctions where travel always stops, however many links show (P5-T1m), and in the world pack the end of a slip road
# where it meets a road the pack does not hold (P5-T13d).
STOP_KINDS = ("tripoint", "mouth", "road left out")


def exit_number(junction: Junction, came: LinkEnd | None, end: LinkEnd, classes) -> int | None:
    """A roundabout's exit, numbered from the one after the way you came in, in the order the traffic goes (DP267):
    1 for the first exit. None where you did not come in, as on entering there, or end is the way you came."""
    if came is None or end is came or not is_roundabout(junction):
        return None
    ends = choices(junction, classes, came)
    if came not in ends or end not in ends:
        return None
    return (ends.index(end) - ends.index(came)) % len(ends)


def is_staggered(junction: Junction, classes) -> bool:
    """A merged junction said as a staggered crossroads (design 5.1): junctions on one road within 20 metres, with
    four or more links; not a road crossing a dual carriageway, whose carriageways were merged across."""
    if junction.kind != "merged":
        return False
    shown = ends_shown(junction, classes)
    return len(choices(junction, classes)) >= 4 and not any(e.link.partner for e in shown)


def is_choice(junction: Junction, classes) -> bool:
    """Whether travel stops at a junction: anything but a place where only two links show, such as a bend between
    two roads or a name change point (design 2.1), counting a dual carriageway's two carriageways as one, so where a
    road splits into the pair is passed through (P5-T2m). A roundabout is always a stop. On a border, a place where
    the areas either side change is a stop, such as where one sea meets another (P5-T2l). A tripoint or a mouth is
    always a stop: on the coast each joins only its two coast links, as the border or river that meets it is in
    another network, and England's coast was travelled from Portsmouth to Norfolk without one (P5-T1m)."""
    shown = choices(junction, classes)
    if is_roundabout(junction) or len(shown) != 2 or junction.kind in STOP_KINDS:
        return True
    if is_border(junction.id.network_type):
        a, b = shown
        return sides(b.link, b.at_start) != sides(a.link, a.at_start)[::-1]
    return False


SLIP_BEHIND_DEG = 90.0   # a slip road leaving a junction more than this from the way you travel leads back behind you


def slip_behind(end: LinkEnd, came: LinkEnd) -> bool:
    """A slip road that leads back behind you, from the way you arrived along came: where an on-slip joins the road
    you travel along, or an off-slip leaves it when you travel a carriageway against the traffic (P5-T13e)."""
    heading = (came.bearing + 180.0) % 360.0
    return getattr(end.link, "slip", False) and _off(end.bearing, heading) > SLIP_BEHIND_DEG


def way_on(junction: Junction, came: LinkEnd | None, classes) -> LinkEnd | None:
    """The one way on through a junction where there is no choice to make, so travel passes through it; None where
    travel stops. As is_choice() says, with one more place passed through (P5-T13e, DP293): travelling along a road
    that is not a slip road, a junction where the only other links are slip roads leading back behind you, as where
    an on-slip joins a motorway: going that way there is nothing to choose. So travel along a motorway stops only at
    junctions with an exit ahead of you, whichever carriageway you are on."""
    if came is None or is_roundabout(junction) or junction.kind in STOP_KINDS:
        return None
    others = [e for e in choices(junction, classes, came) if e is not came]
    if not is_choice(junction, classes):
        return others[0] if len(others) == 1 else None
    if getattr(came.link, "slip", False) or is_border(junction.id.network_type):
        return None
    on = [e for e in others if not slip_behind(e, came)]
    return on[0] if len(on) == 1 and len(on) < len(others) else None


def is_border(network_type: str) -> bool:
    return network_type.startswith("borders-")


def sides(link: Link, forwards: bool) -> tuple[str | None, str | None]:
    """The areas on your left and right going along a border link, forwards or back (P5-T2l)."""
    return (link.left, link.right) if forwards else (link.right, link.left)


def kept(area: str | None, area_left: bool, link: Link, forwards: bool) -> tuple[str | None, bool]:
    """The area you go round, and whether it is on your left, going along a border link (DP279): the same area
    where the link is its border, on whichever side it now is, as when you turn round; else, on a third border,
    the area on the same side as before, or the other where nothing is on that side."""
    left, right = sides(link, forwards)
    if area is not None and area in (left, right):
        return area, left == area
    on_side = left if area_left else right
    if on_side is None:
        return (right if area_left else left), not area_left
    return on_side, area_left


def other_side(area: str | None, area_left: bool, link: Link, forwards: bool) -> str | None:
    """The area on the other side of a border link from the one you go round, going along it."""
    _area, area_left = kept(area, area_left, link, forwards)
    left, right = sides(link, forwards)
    return right if area_left else left


def side_of(link: Link, along_m: float, forwards: bool, lat: float, lon: float) -> str | None:
    """Which side of a link a point beside it is on, going along it forwards or back (P5-T13k): "left", "right", or
    None for a point on the line itself, such as a bus stop mapped on the road. The point is compared with the
    stretch of the link at the distance along it, where the build put the stop."""
    at_lat, at_lon = link.point_at(along_m)
    distance, bearing, _ = geodesy.inverse(at_lat, at_lon, lat, lon)
    if distance < ON_ROAD_M:
        return None
    off = (bearing - link.bearing_at(along_m, forwards)) % 360.0
    if off in (0.0, 180.0):
        return None
    return "right" if off < 180.0 else "left"


def round_end(junction: Junction, came: LinkEnd | None, area: str | None, area_left: bool,
              classes) -> LinkEnd | None:
    """The way on round the area at a junction of borders (DP279): the link leaving it, other than the way you
    came, with the area on the same side; None where the border ends."""
    if area is None:
        return None
    for e in ends_shown(junction, classes):
        if e is came:
            continue
        left, right = sides(e.link, e.at_start)
        if (left if area_left else right) == area:
            return e
    return None


def end_of(junction: Junction, link: Link, at_start: bool) -> LinkEnd | None:
    """The junction's end of a link: the one that starts there (at_start) or finishes there."""
    for e in junction.ends:
        if e.at_start == at_start and same_link(e.link.id, link.id):
            return e
    return None


@dataclass(frozen=True)
class Travelled:
    """Where travel along the network stops (P5-T2h): at a junction with a choice (junction set, came its end of the
    link arrived along), or part way along a link (junction None), such as at the step distance. heading is the way
    you face there: on arrival the last stretch of the real line, part way along the line the way you travel.
    path is the real shape travelled, as (latitude, longitude) points, for the search for what you passed."""
    junction: Junction | None
    came: LinkEnd | None
    link: Link
    along_m: float
    forwards: bool
    heading: float
    distance_m: float
    path: tuple
    features: frozenset = frozenset()   # the features of the links travelled along
    stop: object = None                 # the stop point travel stopped at, part way along (P5-T3b)


def _arriving(link: Link, forwards: bool) -> float:
    """The bearing you reach a link's end at, going forwards or back: the stored bearing of its last stretch of the
    real line (the last 15 metres), so a road that bends before a T-junction leaves you facing its last stretch."""
    return link.arrive if forwards else (link.leave + 180.0) % 360.0


def _add(path: list, piece, keep: bool) -> None:
    if not keep:
        return
    pts = [(float(lat), float(lon)) for lat, lon in piece]
    if path and pts and pts[0] == path[-1]:
        pts = pts[1:]
    path.extend(pts)


def travel(nets, link: Link, along_m: float, forwards: bool, classes, limit_m: float | None = None,
           keep_path: bool = True, stops=()) -> Travelled:
    """Travel along a link from a point along it, the way given (P5-T2h): to the next junction with a choice,
    passing through bends, name change points and junctions where only two links show, and on into another pack
    where the network goes on there (design 7). With limit_m, such as the step distance (DP284), travel stops part
    way after that far, unless the junction is within AT_JUNCTION_M beyond it. Where the network stops with nothing
    beyond, such as at a damaged record, travel stops at the end of the last link read, part way along it."""
    distance = 0.0
    seen: set = set()
    path: list = []
    along: set = set()

    def stopped(at_m: float, stop=None) -> Travelled:
        return Travelled(None, None, link, at_m, forwards, link.bearing_at(at_m, forwards), distance, tuple(path),
                         frozenset(along), stop)

    for _ in range(WALK_LIMIT):
        sign = 1.0 if forwards else -1.0
        if link.feature is not None:
            along.add(link.feature)
        nxt = nets.next_along(link, along_m, forwards, stops)
        into = nets.into_detail(link, along_m, nxt.along_m)   # back into a regional pack's coverage (P5-T2n)
        if into is not None and (limit_m is None or distance + abs(into[0] - along_m) <= limit_m):
            at_m, joined = into
            _add(path, link.piece(along_m, at_m), keep_path)
            distance += abs(at_m - along_m)
            link, along_m, forwards = joined.on.link, joined.on.along_m, joined.forwards
            continue
        if limit_m is not None and distance + nxt.distance_m > limit_m + AT_JUNCTION_M:
            to = along_m + sign * (limit_m - distance)
            _add(path, link.piece(along_m, to), keep_path)
            distance = limit_m
            return stopped(to)
        _add(path, link.piece(along_m, nxt.along_m), keep_path)
        distance += nxt.distance_m
        if nxt.stop is not None:   # a stop point of a chosen category (P5-T3b, NAV-6)
            return stopped(nxt.along_m, nxt.stop)
        junction = nets.junction(nxt.junction)
        if junction is None:
            return stopped(nxt.along_m)
        arrival = _arriving(link, forwards)
        joined = nets.join(junction, link)
        if joined is not None and joined.on is not None:   # carries on part way along a link in another pack
            link, along_m, forwards = joined.on.link, joined.on.along_m, joined.forwards
            continue
        came = end_of(junction, link, not forwards)
        if joined is not None and joined.junction is not None:   # the same junction in another pack
            junction = joined.junction
            came = junction.end_towards((arrival + 180.0) % 360.0)
        key = (junction.id.pack, junction.id.network_type, junction.id.number)
        out = way_on(junction, came, classes)
        if out is None or key in seen:
            return Travelled(junction, came, link, nxt.along_m, forwards, arrival, distance, tuple(path),
                             frozenset(along))
        seen.add(key)
        link, forwards = out.link, out.at_start
        along_m = 0.0 if forwards else out.link.length_m
    return stopped(along_m)


def detail_ends(nets, junction: Junction | None) -> bool:
    """Whether a junction travel stopped at is the edge of the street detail (P5-T2n, DP271): an edge point, where
    a regional pack's network was cut, at which no pack carries the line on (travel would have joined it), but a
    less detailed pack, such as the world pack with only its main roads, has the network there. Where no other
    pack has the network, the edge point is a dead end, as design 7 says."""
    if junction is None or junction.kind != "edge point":
        return False
    t = junction.id.network_type
    return any(p != junction.id.pack for p in nets.answering(junction.lat, junction.lon, t))


def ahead(nets, link: Link, along_m: float, forwards: bool, classes) -> Ahead:
    """Follow a link from a point along it, the way given, to the next junction with a choice (see the module), as
    travel() goes, without keeping its path."""
    t = travel(nets, link, along_m, forwards, classes, keep_path=False)
    return Ahead(t.junction, t.distance_m, t.link, t.forwards)


def _off(a: float, b: float) -> float:
    """How far apart two bearings are, 0 to 180 degrees."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def _line_name(link: Link) -> str | None:
    """The name a road is followed by: its name, else its number; None for an unnamed link, and for a slip road,
    which OpenStreetMap often numbers as its motorway but is not followed as it (P5-T13e)."""
    if getattr(link, "slip", False):
        return None
    return link.name or link.ref or None


def end_of_way(junction: Junction, way) -> LinkEnd | None:
    """The junction's end that a Way (mapcore/world/network.py) names."""
    if way is None:
        return None
    for e in junction.ends:
        if e.at_start == way.at_start and same_link(e.link.id, way.link):
            return e
    return None


def _same_way(came: LinkEnd, end: LinkEnd) -> bool:
    """Whether leaving along end goes the same way along the water as arriving along came did: downstream after
    downstream (came is the end of its link, as you reached it going forwards), upstream after upstream. A link with
    no direction of flow never does."""
    return end.link.flows and end.at_start == (not came.at_start)


def arrival_choice(junction: Junction, came: LinkEnd | None, arrival: float, classes) -> LinkEnd | None:
    """Up's choice on arrival at a junction (DP282, user experience description 5.5), in order: the link with the
    same name as the one you came along, wherever it goes, even round a sharp turn; else the link nearest straight
    ahead, if one is within CHOICE_AHEAD_DEG of it; else none, and Up is blocked until you choose. Where two links
    have the name, the one nearer ahead; on a river, the one going on the way the water goes, as you went, before
    one nearer ahead that goes the other way, so a side channel of the same name that flows back towards you is
    never followed back upstream (P5-T13m). The way you came is never the choice, nor the other carriageway of it."""
    others = [e for e in choices(junction, classes, came) if e is not came]
    if not others:
        return None
    name = _line_name(came.link) if came is not None else None
    if name is not None:
        same = [e for e in others if _line_name(e.link) == name]
        if came.link.flows:
            onward = [e for e in same if _same_way(came, e)]
            same = onward or same
        if same:
            return min(same, key=lambda e: _off(e.bearing, arrival))
    best = min(others, key=lambda e: _off(e.bearing, arrival))
    return best if _off(best.bearing, arrival) <= CHOICE_AHEAD_DEG else None


def next_choice(junction: Junction, chosen: LinkEnd | None, heading: float, clockwise: bool, classes,
                came: LinkEnd | None = None) -> LinkEnd | None:
    """Right (clockwise) or Left (anticlockwise) round a junction's links that show, the way you came among them,
    and round again after the last, a dual carriageway once (choices()). From the chosen link, the next in the
    junction's order; with none chosen, the first link round from the way you face. None where no link shows."""
    ends = choices(junction, classes, came)
    if not ends:
        return None
    if is_roundabout(junction):   # in the order the traffic goes, which is anticlockwise where it keeps right
        ends = sorted(ends, key=lambda e: e.bearing % 360.0)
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
