"""The drive of shape mode (P6-T37; TCH-5, SON-10, AD-10): round the edge of one part of an area, clockwise from its
most northerly point, heard as beacons.

Each beacon is a compass direction, north, east, south or west, and has a pitch of its own. The beacons switched on
play in turn, one a beat, each from its direction relative to the way the drive is heading, and lower when behind, so
a bend in the edge is heard as the beacons swinging round.

Nothing here plays a sound or keeps a clock: the session asks for a beat when one is due (drive_due), and the shells
play what it answers, as they do for a drive on the map.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import shapely

from mapcore.geo import geodesy
from mapcore.shape import measures as M

BEAT_S = 0.4              # from one beacon to the next
LAP_S = 60.0              # the automatic speed goes round in about this long
DETAIL_PIXELS = 8.0       # the edge is driven at about this many pixels of the scale, so only the main bends at first
# Each beacon's bearing and pitch, in the order they take turns, clockwise. The pitches are highest in the north and
# lowest in the south, and further apart than the drop in pitch behind you (0.84), so a beacon behind you is never at
# the pitch of another.
BEACONS = {"north": (0.0, 1.6), "east": (90.0, 1.2), "south": (180.0, 0.675), "west": (270.0, 0.9)}


@dataclass
class Drive:
    """A drive round one part. The points run clockwise from the most northerly, and end where they began."""
    xy: np.ndarray            # in the shape's own projection
    along: np.ndarray         # how far round each point is, in metres on the ground
    projection: object
    reach_m: float            # an edge within this of a neighbour is a border
    at_m: float = 0.0         # how far round the drive is
    running: bool = False
    due: float = 0.0          # when the next beat is, by the session's clock
    beat: int = 0             # beats so far, which say whose turn it is
    edge: object = None       # what the edge was last said to be: a neighbour's name, or "" for coast
    edge_next: object = None  # what it was at the last beat: said once it is the same for two beats

    @property
    def length_m(self) -> float:
        return float(self.along[-1])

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


def make(shape, part, tolerance: float) -> Drive:
    """The drive round a part's edge, at a tolerance in metres. Holes in it, such as lakes, are not driven round."""
    xy = ring_of(part.geom, tolerance)[:-1]
    lat, _lon = shape.projection.inverse_many(xy)
    xy = np.roll(xy, -int(np.argmax(lat)), axis=0)
    xy = np.vstack([xy, xy[:1]])
    # Points between the corners, so a long side is measured on the ground, and followed, as it bows.
    line = shapely.segmentize(shapely.LineString(xy), max(shapely.length(shapely.LineString(xy)) / 2000.0, 1.0))
    xy = shapely.get_coordinates(line)
    lat, lon = shape.projection.inverse_many(xy)
    p, q = np.radians(lat), np.radians(lon)
    h = np.sin(np.diff(p) / 2) ** 2 + np.cos(p[:-1]) * np.cos(p[1:]) * np.sin(np.diff(q) / 2) ** 2
    steps = 2.0 * M.EARTH_R * np.arcsin(np.minimum(1.0, np.sqrt(h)))
    return Drive(xy=xy, along=np.concatenate([[0.0], np.cumsum(steps)]), projection=shape.projection,
                 reach_m=M.BORDER_REACH * tolerance)


def edge_at(shape, drive: Drive) -> str | None:
    """What the edge is here: the neighbour's name, "" for coast, or None when the neighbours are not known."""
    if shape.neighbours is None:
        return None
    if not len(shape.neighbour_names):
        return ""
    near = shape.neighbours.query_nearest(shapely.Point(drive.xy_at(drive.at_m)), max_distance=drive.reach_m)
    return shape.neighbour_names[int(near[0])] if len(near) else ""


def auto_speed_kmh(length_m: float) -> float:
    """The speed that goes round in about LAP_S, to two figures: 330,000 kilometres an hour for Chad."""
    kmh = max(length_m / LAP_S * 3.6, 1.0)
    size = 10.0 ** (math.floor(math.log10(kmh)) - 1)
    return max(1.0, float(round(round(kmh / size) * size)))
