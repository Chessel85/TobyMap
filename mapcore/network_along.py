"""Distance along a line (P5-T5a; INF-12, DP16, DP17).

The distance along one road, river, railway or other line of a network, from the measure start to where you are:
not the shortest way, which TobyMap never works out (DP17), but the one line both points are on, followed through
its junctions while it keeps its name.

along() does it in four steps:

1. The line where you are: the nearest link within REACH_M of a network type that is a line (roads and paths,
   railways, waterways; not borders or the coast, which have no one name to follow). prefer, given, is asked of each
   link first, so the current feature, or the line network mode is on, is the line measured along where several
   meet, as at a junction.
2. The measure start on the same line: the nearest link to it within REACH_M that is the same line, by name, else
   by number, else by feature; an unnamed link is only itself.
3. From where you are, both ways along the line at once: to the end of each link, then through its junction onto
   the one link leading away that is the same line. The two carriageways of a dual carriageway leaving the same way
   are one (network_mode.choices), and a start on the other carriageway is found on the one followed. Where the
   network goes on in another pack, the walk goes on there (Networks.join).
4. The answer: found one way, its distance; found both ways, as round a loop, both; else refused, saying why: the
   line forks with the same name both ways, or the start is not on it (no connection).

A way stops at a dead end of the line, at a junction it has passed through already, or after LINKS_MAX links. Once
one way has found the start, the other goes on only while it is within OTHER_WAY of that distance, so a long river
is not followed to its source to show there is no second way.

Only the standard library and the store, so it runs in Pyodide.
"""
from __future__ import annotations

from dataclasses import dataclass

from mapcore.network_mode import choices, end_of
from mapcore.store.network import Link, OnLink
from mapcore.world.network import same_link

REACH_M = 50.0           # how near a line each point must be to be on it
LINKS_MAX = 20_000       # links followed each way at most
OTHER_WAY = (10.0, 1000.0)   # once found one way at D metres, the other way is followed to 10 D + 1000 metres
HERE_M = 1.0             # the start this near where you are, along the line, is here


@dataclass(frozen=True)
class Along:
    """The answer. outcome is one of:

    * "along": the start is distance_m along the line from where you are;
    * "two_ways": it is distance_m one way and other_m the other, as round a loop;
    * "here": you are at the start;
    * "not_on_line": where you are is not on a line of a network;
    * "not_continuous": the start is not on the same line, or the line does not join them;
    * "fork": the line forks with the same name both ways before the start is reached.

    link is the line's link where you are, for its name; None for not_on_line."""
    outcome: str
    link: Link | None = None
    distance_m: float = 0.0
    other_m: float = 0.0


def line_types(types) -> list[str]:
    """The network types that are lines with names to follow: not borders, not the coast."""
    return [t for t in types if not t.startswith("borders-") and t != "coast"]


def same_line(a: Link, b: Link) -> bool:
    """Whether two links are the same line: by name, else by number, else by feature; an unnamed, unnumbered link
    without a feature is only itself."""
    if a.name or b.name:
        return a.name == b.name
    if a.ref or b.ref:
        return a.ref == b.ref
    if a.feature is not None or b.feature is not None:
        return a.feature == b.feature
    return same_link(a.id, b.id)


def _here(nets, lat: float, lon: float, types, prefer) -> OnLink | None:
    """The line where you are: the nearest link that prefer says yes to, of any of the types, else the nearest."""
    for accept in ((prefer, None) if prefer is not None else (None,)):
        found = [on for t in types if (on := nets.nearest(lat, lon, t, within_m=REACH_M, accept=accept)) is not None]
        if found:
            return min(found, key=lambda on: on.away_m)
    return None


class _Way:
    """One way along the line from where you are: the link it is on, from where along it, and which way."""

    def __init__(self, nets, link: Link, along_m: float, forwards: bool, start: OnLink, start_at: tuple):
        self.nets, self.link, self.along_m, self.forwards = nets, link, along_m, forwards
        self.start, self.start_at = start, start_at
        self.distance = 0.0
        self.outcome: str | None = None    # "found", "end" or "fork" once it stops
        self.seen: set = set()

    def _target_on(self, link: Link) -> float | None:
        """How far along link the start is, if it is on link or on its other carriageway; else None."""
        if same_link(link.id, self.start.link.id):
            return self.start.along_m
        if link.partner and link.partner == self.start.link.id.number and link.id.pack == self.start.link.id.pack \
                and link.id.network_type == self.start.link.id.network_type:
            return link.locate(*self.start_at)[0]
        return None

    def step(self) -> None:
        """Along the rest of the link: the start, if it is ahead on it; else on through the junction at its end."""
        link, here = self.link, self.along_m
        t = self._target_on(link)
        if t is not None and ((t - here) >= -HERE_M if self.forwards else (here - t) >= -HERE_M):
            self.distance += abs(t - here)
            self.outcome = "found"
            return
        self.distance += (link.length_m - here) if self.forwards else here
        junction = self.nets.junction(link.end if self.forwards else link.start)
        if junction is None:
            self.outcome = "end"
            return
        joined = self.nets.join(junction, link)
        if joined is not None and joined.on is not None:   # it goes on part way along a link in another pack
            if not same_line(joined.on.link, link):
                self.outcome = "end"
                return
            self.link, self.along_m, self.forwards = joined.on.link, joined.on.along_m, joined.forwards
            return
        came = end_of(junction, link, not self.forwards)
        if joined is not None and joined.junction is not None:   # the same junction in another pack
            junction = joined.junction
            arriving = link.arrive if self.forwards else (link.leave + 180.0) % 360.0
            came = junction.end_towards((arriving + 180.0) % 360.0)
        key = (junction.id.pack, junction.id.network_type, junction.id.number)
        if key in self.seen:
            self.outcome = "end"
            return
        self.seen.add(key)
        onward = [e for e in choices(junction, None, came) if e is not came and same_line(e.link, link)]
        if not onward:
            self.outcome = "end"
            return
        if len(onward) > 1:
            self.outcome = "fork"
            return
        out = onward[0]
        self.link, self.forwards = out.link, out.at_start
        self.along_m = 0.0 if out.at_start else out.link.length_m


def along(nets, start_lat: float, start_lon: float, lat: float, lon: float, types=None, prefer=None) -> Along:
    """The distance along the line from the start (start_lat, start_lon) to where you are (lat, lon). types, given,
    are the network types to look in (network mode's own); else every line type there. prefer, given, is asked of
    each link where you are, to choose the line among several (see the module)."""
    types = line_types(nets.types_at(lat, lon) if types is None else types)
    here = _here(nets, lat, lon, types, prefer)
    if here is None:
        return Along("not_on_line")
    line = here.link
    t = line.id.network_type
    start = nets.nearest(start_lat, start_lon, t, within_m=REACH_M, accept=lambda k: same_line(k, line))
    if start is None:
        return Along("not_continuous", line)
    if same_link(start.link.id, line.id) and abs(start.along_m - here.along_m) < HERE_M:
        return Along("here", line)
    ways = [_Way(nets, line, here.along_m, forwards, start, (start_lat, start_lon)) for forwards in (True, False)]
    found: float | None = None
    for _ in range(LINKS_MAX):
        going = [w for w in ways if w.outcome is None]
        if found is not None:
            going = [w for w in going if w.distance <= OTHER_WAY[0] * found + OTHER_WAY[1]]
        if not going:
            break
        for w in going:
            w.step()
            if w.outcome == "found" and found is None:
                found = w.distance
    reached = sorted(w.distance for w in ways if w.outcome == "found")
    if len(reached) == 2:
        if reached[0] < HERE_M:
            return Along("here", line)
        return Along("two_ways", line, reached[0], reached[1])
    if reached:
        if reached[0] < HERE_M:
            return Along("here", line)
        return Along("along", line, reached[0])
    if any(w.outcome == "fork" for w in ways):
        return Along("fork", line)
    return Along("not_continuous", line)
