"""Where you are in network mode (P5-T2b; NAV-5, NAV-11, NAV-12; architecture 7.7, user experience description 5.5).

Network mode keeps its own state in the world model, beside the place, the heading and the orientation:

* the network type you travel on, such as roads or borders-counties (DP275);
* the junction you are at, or the link you are part way along and how far along it, and which way along it you
  face;
* the way you faced on arrival at the junction: relative directions are measured from it while you turn through
  the choices (DP276);
* the chosen link, which Up travels along, and the link you came along, said as "Back" among the choices;
* on a border, the area you go round and which side of you it is on (P5-T2l, DP279);
* the orientation and movement mode to put back on leaving (NAV-12: leaving puts the orientation back).

The way you face now is the world's own heading, in free facing, so the sound scene, the beacon and look around
follow it as in any other mode; it is not kept twice.

Junctions and links are named by the store's JunctionId and LinkId (mapcore/store/network.py). A LinkId carries
the pack tile of the record it was read from, and a link is stored in both its ends' records, so one link can have
two ids: same_link() compares them by pack, network type and number.

Nothing here reads the store, so the world model stays plain data; the session asks the store (P5-T2c onwards).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

if TYPE_CHECKING:   # plain data here: the ids are only carried
    from mapcore.store.network import JunctionId, LinkId


def same_link(a: "LinkId | None", b: "LinkId | None") -> bool:
    """Whether two link ids name the same link, whichever record each was read from."""
    if a is None or b is None:
        return a is b
    return (a.pack, a.network_type, a.number) == (b.pack, b.network_type, b.number)


@dataclass(frozen=True)
class Way:
    """A link as a way out of a junction: the link, and whether it starts at the junction. A loop leaves its
    junction twice, once at each end, so the link alone cannot tell its two ways apart."""
    link: "LinkId"
    at_start: bool

    def same(self, other: "Way | None") -> bool:
        return other is not None and self.at_start == other.at_start and same_link(self.link, other.link)


@dataclass
class NetworkState:
    """Where you are in network mode. Either at a junction (junction set, link None), or part way along a link
    (link and along_m set, junction None)."""
    network_type: str
    orientation_before: str            # put back on leaving (NAV-12)
    mode_before: str = "stepping"      # the movement mode put back on leaving
    junction: "JunctionId | None" = None
    link: "LinkId | None" = None
    along_m: float = 0.0               # how far along the link from its start, in metres
    towards_end: bool = True           # part way along: facing towards the link's end junction, else its start
    arrival: float = 0.0               # the heading you had on arrival, from the last stretch of the real line
    chosen: Way | None = None          # the link Up travels along; None when there is no choice (blocked)
    came: Way | None = None            # the way you arrived by, as a way out of this junction: "Back"
    classes: tuple | None = None       # the classes of link that show, such as ("road",); None for all (P5-T2c)
    area: str | None = None            # on a border, the area you go round (P5-T2l, DP279)
    area_left: bool = True             # and whether it is on your left, the way you face or last travelled
    stop: object = None                # the stop point you stopped at, while you are still at it (P5-T3c)
    # The route behind you, for Down to go back over junction by junction (P5-T13h): for each junction Up left,
    # newest last, (the junction, the way you had come into it, the way you left it by).
    trail: list = field(default_factory=list)
    # Arrived at this junction by Down (P5-T13au): every road there is said, the way you came among them, as the
    # road you came back along is ahead of you
    backwards: bool = False

    def __post_init__(self):
        if (self.junction is None) == (self.link is None):
            raise ValueError("network mode is at a junction or on a link, not both or neither")

    @property
    def at_junction(self) -> bool:
        return self.junction is not None

    def at(self, junction: "JunctionId", arrival: float, came: Way | None = None, chosen: Way | None = None,
           backwards: bool = False) -> None:
        """Arrive at a junction, facing arrival, having come along came; backwards when you came by Down."""
        self.junction, self.link, self.along_m, self.stop = junction, None, 0.0, None
        self.arrival, self.came, self.chosen = float(arrival) % 360.0, came, chosen
        self.backwards = bool(backwards)

    def on(self, link: "LinkId", along_m: float, towards_end: bool, arrival: float) -> None:
        """Stop part way along a link, facing along it towards its end or its start. Part way along there is no
        choice: Up goes on the way you face, and Left and Right turn you round (P5-T2e)."""
        self.junction, self.link, self.stop = None, link, None
        self.along_m, self.towards_end = max(0.0, float(along_m)), bool(towards_end)
        self.arrival, self.came, self.chosen = float(arrival) % 360.0, None, None
        self.backwards = False

    def copy(self) -> "NetworkState":
        """A copy to put back, such as at the end of a scratch journey (P5-T2k)."""
        return replace(self, trail=list(self.trail))
