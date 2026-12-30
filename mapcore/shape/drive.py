"""The drive of shape mode (P6-T37, P6-T38; TCH-5, SON-10, AD-10): round the edge of one part of an area, clockwise
from 12 o'clock, the edge due north of the part's middle, heard as beacons.

Each beacon is a compass direction, north, east, south or west, and has a sound of its own, which never stops while
the drive goes on (P6-T39). It comes from its direction relative to the way the drive is heading, lower and duller the
further it is behind, so a bend in the edge is heard as the beacon swinging round.

Following a beacon (P6-T40) is the other way to drive: one beacon goes round the edge and you steer a car after it,
with Left and Right, to keep it ahead of you. How long a key is held tells how far the edge turns.

Nothing here plays a sound or keeps a clock: the session asks for a beat when one is due (drive_due), and the shells
play what it answers, as they do for a drive on the map.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import shapely

from mapcore.geo import geodesy
from mapcore.shape import measures as M

BEAT_S = 0.2              # from one move of the drive to the next; the beacons glide between them
DETAIL_PIXELS = 8.0       # the edge is driven at about this many pixels of the scale, so only the main bends at first
STOP_S = 0.1              # the beacons fade out over this when the drive stops
# What is said on the way, in the spatial voice (P6-T41): one sentence at a time, each once the one before it has been
# heard, reckoned from its length at the voice's usual speed. The shells make sure of it, and of the pause between
# (P6-T44), so a long one is never talked over.
SENTENCE_PAUSE_S = 0.45
WORDS_START_S, WORDS_LETTER_S = 0.6, 0.075
CLEAR_DEG = 1.0           # this far round from the line it started from, a drive is clear of it
VOICE_DEG = -30.0         # from the left, half way over in stereo, so it is not where the beacon is (P6-T43, P6-T44)
# Each beacon's bearing. Its sound is the earcon beacon_north and so on.
BEACONS = {"north": 0.0, "east": 90.0, "south": 180.0, "west": 270.0}

# Following a beacon (P6-T40).
FOLLOW_BEAT_S = 0.1       # quicker beats than the drive's, so a key is heard at once
FOLLOW_DETAIL_PIXELS = 24.0   # the edge followed is smoother than the one driven, as a car cannot follow every inlet
FULL_LOCK_DEG_S = 37.5    # the tightest turn, at any speed: a right angle in about two and a half seconds
LOCK_S = 0.4              # holding a key builds up to full lock over this
STRAIGHTEN_S = 0.15       # letting go is back to straight ahead in this, from full lock
# The car goes at the beacon's speed while it is the starting distance behind. Nearer, it eases off, and further
# back it makes up ground, so cutting a corner never overtakes the beacon and going wide never loses it.
EASE_SLOWEST, EASE_FASTEST = 0.5, 1.5
NEAR_S = 1.0              # within this many seconds' travel of the beacon, it is heard from the way it goes (P6-T44)
QUIET_S = 2.0             # not steered for this long, the car's way is said once (P6-T43)
LONGEST_STEP_S = 0.5      # a clock later than this holds the car and the beacon still for the rest


@dataclass
class Car:
    """The car that follows the beacon, on the flat of the shape's projection. Headings are clockwise from its up."""
    x: float
    y: float
    heading: float
    lead_m: float         # how far behind the beacon it keeps
    then: float           # when it was last moved, by the session's clock
    lock: float = 0.0     # how far the wheel is turned: -1 full left, 1 full right

    def bearing_to(self, xy) -> float:
        return math.degrees(math.atan2(xy[0] - self.x, xy[1] - self.y)) % 360.0

    def distance_to(self, xy) -> float:
        return math.hypot(xy[0] - self.x, xy[1] - self.y)

    def move(self, wanted: int, speed_m_s: float, seconds: float) -> None:
        """Drive on, with the key held: -1 Left, 1 Right, 0 neither."""
        if wanted and self.lock * wanted < 0:
            self.lock = 0.0   # the other key: at once from straight ahead
        change = seconds / (LOCK_S if wanted else STRAIGHTEN_S)
        self.lock += max(-change, min(change, wanted - self.lock))
        self.heading = (self.heading + FULL_LOCK_DEG_S * self.lock * seconds) % 360.0
        way = math.radians(self.heading)
        self.x += math.sin(way) * speed_m_s * seconds
        self.y += math.cos(way) * speed_m_s * seconds


@dataclass
class Drive:
    """A drive round one part. The points run clockwise from 12 o'clock, and end where they began."""
    xy: np.ndarray            # in the shape's own projection
    along: np.ndarray         # how far round each point is, in metres on the ground; tracing, in views (P6-T55)
    projection: object
    reach_m: float            # an edge within this of a neighbour is a border
    six_m: float              # how far round 6 o'clock is
    at_m: float = 0.0         # how far round the drive is
    running: bool = False
    due: float = 0.0          # when the next beat is, by the session's clock
    beat: int = 0             # moves so far: 0 for a drive not yet started
    edge: object = None       # what the edge was last said to be: a neighbour's name, or "" for coast
    edge_next: object = None  # what it was at the last beat: said once it is the same for two beats
    middle: tuple = (0.0, 0.0)   # the part's geometric centre, the middle of the clock, as (lat, lon)
    from_hour: int | None = 12   # the line of the clock started from, until well clear of it: it was said at the start
    clock_at: float | None = None   # the bearing from the middle at the last look
    to_say: list = field(default_factory=list)   # what waits for the spatial voice
    voice_free: float = 0.0   # when the label being said will have been heard
    then: float | None = None   # tracing (P6-T51): when it was last moved, by the session's clock; None to start from now
    began_m: float = 0.0        # where it started, 12 or 6 o'clock, for Space to go back to (P6-T52, P6-T53)
    screen: tuple | None = None   # tracing: where each point is on the screen, and the view that was reckoned on
    # Tracing the edge in one grid cell (P6-T54): the cell, None for the whole edge; how far round each stretch of edge
    # in view starts; the stretch it is on, None to look afresh; and the silent beats left before the next one sounds.
    view: tuple | None = None
    starts: np.ndarray | None = None
    stretch: int | None = None
    hush: int = 0
    car: Car | None = None    # following a beacon: the car, once under way; at_m is then the beacon
    quiet_from: float | None = None   # when it was last steered or set off; None once its way has been said
    speed_m_s: float = 1.0    # how fast it last went
    plan: tuple | None = None   # a line's drive (P6-T97): what it was made for, and what to say, as (seconds, text)
    looked_s: float | None = None   # how many seconds along it was at the last look for that
    hours: bool = True        # an area's edge has the hours of the clock; a line's main route has none (P6-T96)
    steer: int = 0            # the key held: -1 Left, 1 Right, 0 neither

    @property
    def length_m(self) -> float:
        return float(self.along[-1])

    def jump(self, metres: float) -> None:
        """To another place on the edge: what the edge is there is said afresh."""
        self.at_m = self.began_m = metres
        self.edge = self.edge_next = self.clock_at = None
        self.from_hour = 6 if metres else 12
        self.to_say = []
        self.car = None
        self.stretch, self.hush = None, 0
        self.looked_s = None

    def hour_crossed(self, xy) -> int | None:
        """The hour whose line, out from the part's middle, was crossed since the last look, going to xy: 1 to 12,
        every time, either way (P6-T42). None for no line, or the line started from while still beside it."""
        if not self.hours:
            return None
        now = geodesy.bearing_deg(*self.middle, *self.projection.inverse(*xy))
        was, self.clock_at = self.clock_at, now
        if was is None:
            return None
        started = self.from_hour
        if started is not None and abs((now - started * 30.0 + 180.0) % 360.0 - 180.0) > CLEAR_DEG:
            self.from_hour = None
        turned = (now - was + 180.0) % 360.0 - 180.0
        a, b = was / 30.0, (was + turned) / 30.0
        line = math.floor(b) if turned > 0 else math.ceil(b)
        if not (line > math.floor(a) if turned > 0 else line < math.ceil(a)):
            return None
        hour = line % 12 or 12
        return None if hour == started else hour

    def pause(self) -> None:
        """Stopped where it is, the wheel straight again."""
        self.running, self.steer = False, 0
        if self.car is not None:
            self.car.lock = 0.0

    def aim(self) -> tuple[float, float]:
        """Where the beacon is heard from: where it is, but with the car nearly on it, on along the edge from there, as
        something you are on top of has no direction, and the gap may be set to nothing (P6-T44)."""
        at = self.xy_at(self.at_m)
        near = self.speed_m_s * NEAR_S
        short = near - self.car.distance_to(at)
        if short <= 0:
            return at
        a = min(self.at_m, self.length_m - near)
        (x0, y0), (x1, y1) = self.xy_at(a), self.xy_at(a + near)
        long = math.hypot(x1 - x0, y1 - y0) or 1.0
        return at[0] + (x1 - x0) / long * short, at[1] + (y1 - y0) / long * short

    def off_the_nose(self) -> float:
        """How far round the beacon is from the way the car points, -180 to 180, right positive."""
        return (self.car.bearing_to(self.aim()) - self.car.heading + 180.0) % 360.0 - 180.0

    def loudness(self) -> float:
        """1 with the beacon at its gap or nearer, falling to a half when the car is far behind."""
        return max(0.5, min(1.0, max(self.car.lead_m, self.speed_m_s)
                            / max(self.car.distance_to(self.xy_at(self.at_m)), 1.0)))

    def _ease(self) -> float:
        """How many times the beacon's speed the car goes, to keep its gap. A car that has overtaken it waits."""
        car, at = self.car, self.xy_at(self.at_m)
        away = car.distance_to(at)
        if away < self.speed_m_s and abs(self.off_the_nose()) > 90.0:
            away = -away
        return max(EASE_SLOWEST, min(EASE_FASTEST, 1.0 + (away - car.lead_m) / max(car.lead_m, self.speed_m_s)))

    def car_bearing(self) -> float:
        """The compass bearing the car travels, on the ground."""
        car, way, on = self.car, math.radians(self.car.heading), self.length_m / 1000.0
        return geodesy.bearing_deg(*self.projection.inverse(car.x, car.y),
                                   *self.projection.inverse(car.x + on * math.sin(way), car.y + on * math.cos(way)))

    def travelling(self, now: float) -> float | None:
        """The compass bearing the car travels, once it has not been steered for QUIET_S; None before that, and once
        it has been said (P6-T43)."""
        if self.car is None or self.quiet_from is None or now - self.quiet_from < QUIET_S - 1e-6:
            return None
        self.quiet_from = None
        return self.car_bearing()

    def follow(self, speed_m_s: float, now: float, gap_s: float) -> None:
        """Bring the beacon and the car up to now (P6-T40), the beacon to be gap_s seconds' travel ahead. The first
        time, the car is put on the edge where the drive is, facing the beacon, which starts ahead of it."""
        self.speed_m_s = speed_m_s
        if self.car is None:
            x, y = self.xy_at(self.at_m)
            self.at_m = min(self.at_m + speed_m_s * gap_s, self.length_m)
            self.car = Car(x, y, 0.0, 1.0, now)
            self.car.heading = self.car.bearing_to(self.aim())
        car = self.car
        if self.steer:
            self.quiet_from = now
        car.lead_m = speed_m_s * gap_s
        left = min(max(0.0, now - car.then), LONGEST_STEP_S)
        car.then = now
        while left > 1e-9:
            step = min(left, 0.02)
            left -= step
            self.at_m = min(self.at_m + speed_m_s * step, self.length_m)
            car.move(self.steer, speed_m_s * self._ease(), step)

    @property
    def finished(self) -> bool:
        return self.at_m >= self.length_m

    def xy_at(self, metres: float) -> tuple[float, float]:
        return (float(np.interp(metres, self.along, self.xy[:, 0])),
                float(np.interp(metres, self.along, self.xy[:, 1])))

    def heading(self, ahead_m: float) -> float:
        """The compass bearing driven from here over the next ahead_m metres, on the ground, not in the projection,
        whose north leans away from its middle."""
        start = min(self.at_m, self.length_m)
        end = min(start + max(ahead_m, 1.0), self.length_m)
        if end - start < 1.0:
            start = max(0.0, end - 1.0)
        a = self.projection.inverse(*self.xy_at(start))
        b = self.projection.inverse(*self.xy_at(end))
        return geodesy.bearing_deg(*a, *b)


def ring_of(geom, tolerance: float) -> np.ndarray:
    """A part's outer edge at a tolerance, clockwise. A part too small for it keeps more of its points."""
    while True:
        simple = shapely.simplify(geom.exterior, tolerance)
        if len(simple.coords) >= 8 or tolerance < 1.0 or len(simple.coords) == len(geom.exterior.coords):
            break
        tolerance /= 2.0
    xy = shapely.get_coordinates(simple)
    x, y = xy[:, 0], xy[:, 1]
    twice_area = float(np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]))
    return xy[::-1] if twice_area > 0 else xy


def clock_points(shape, part, xy: np.ndarray):
    """12 and 6 o'clock on a closed ring: where the meridian through the part's middle, its geometric centre, meets
    the ring furthest north and furthest south, each as (the ring's segment, the point). When the meridian meets it
    only once, as round a pole, 6 o'clock is None; when never, 12 o'clock is the most northerly point."""
    middle = part.geom.centroid
    _lat0, lon0 = shape.projection.inverse(middle.x, middle.y)
    lat, lon = shape.projection.inverse_many(xy)
    off = (lon - lon0 + 180.0) % 360.0 - 180.0
    a, b = off[:-1], off[1:]
    k = np.flatnonzero(((a <= 0) != (b <= 0)) & (np.abs(a - b) < 180.0))   # not where it passes the far side
    if not len(k):
        top = int(np.argmax(lat[:-1]))
        return (top, xy[top]), None
    t = a[k] / (a[k] - b[k])
    lats = lat[k] + t * (lat[k + 1] - lat[k])
    points = xy[k] + t[:, None] * (xy[k + 1] - xy[k])
    top, bottom = int(np.argmax(lats)), int(np.argmin(lats))
    return (int(k[top]), points[top]), (int(k[bottom]), points[bottom]) if len(k) > 1 else None


def make(shape, part, tolerance: float) -> Drive:
    """The drive round a part's edge, at a tolerance in metres. Holes in it, such as lakes, are not driven round."""
    # Points between the corners, so a long side is measured on the ground, and followed, as it bows.
    line = shapely.LineString(ring_of(part.geom, tolerance))
    xy = shapely.get_coordinates(shapely.segmentize(line, max(line.length / 2000.0, 1.0)))
    (k, twelve), six = clock_points(shape, part, xy)
    xy = np.vstack([twelve, xy[k + 1:-1], xy[:k + 1], twelve])
    along = M.along_ground(shape.projection, xy)
    six_m = float(along[-1]) / 2.0
    if six is not None:
        flat = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(xy, axis=0).T))])
        six_m = float(np.interp(shapely.LineString(xy).project(shapely.Point(six[1])), flat, along))
    centre = part.geom.centroid
    return Drive(middle=shape.projection.inverse(centre.x, centre.y), xy=xy, along=along, projection=shape.projection, reach_m=M.BORDER_REACH * tolerance, six_m=six_m)


def route_of(shape, tolerance: float) -> np.ndarray:
    """A line's main route at a tolerance, from its start to its end (P6-T96). A short one keeps more of its points."""
    line = shapely.LineString(shape.line.route)
    while True:
        simple = shapely.simplify(line, tolerance)
        if len(simple.coords) >= 8 or tolerance < 1.0 or len(simple.coords) == len(line.coords):
            return shapely.get_coordinates(simple)
        tolerance /= 2.0


def make_line(shape, tolerance: float) -> Drive:
    """The drive along a line's main route (P6-T96). Its 12 and 6 o'clock are its start and half way along."""
    line = shapely.LineString(route_of(shape, tolerance))
    xy = shapely.get_coordinates(shapely.segmentize(line, max(line.length / 2000.0, 1.0)))
    along = M.along_ground(shape.projection, xy)
    return Drive(xy=xy, along=along, projection=shape.projection, reach_m=0.0, six_m=float(along[-1]) / 2.0,
                 hours=False)


def edge_at(shape, drive: Drive, back_m: float = 0.0) -> str | None:
    """What the edge is here, or back_m before here: the neighbour's name, "" for coast, or None when the neighbours are not known."""
    if shape.neighbours is None:
        return None
    if not len(shape.neighbour_names):
        return ""
    near = shape.neighbours.query_nearest(shapely.Point(drive.xy_at(max(0.0, drive.at_m - back_m))), max_distance=drive.reach_m)
    return shape.neighbour_names[int(near[0])] if len(near) else ""
