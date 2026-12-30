"""What a line passes, in shape mode (P6-T97; TCH-5): the countries, regions and counties the main route of a road, a
railway or a river goes through, and the towns near it, said on a drive or a trace as an area's neighbours are.

look() finds them, in the background, after the measures. The areas are looked up a little to each side of the route,
not on it, as a river is often itself the border: the Danube then has Slovakia on one side and Hungary on the other,
and is not said to cross between them at every bend. A stretch too short to matter is passed over.

There is seldom time to say everything, so plan() chooses for the time a drive or a trace takes: a country before a
region, a region before a large town, and so on, each said where it is, none over another. A slower drive says more.

The layers are the packs' own, the same in every country. RouteCommands is a mixin of ShapeCommands.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import shapely

from mapcore.describe import describer, say
from mapcore.describe import words
from mapcore.shape import drive as D
from mapcore.shape import measures as M

LEVELS = (("countries", 1e9), ("regions", 2e7), ("counties", 6e4))   # each with its weight, against a town's population
PLACES, SMALL_PLACES = "towns", "villages"
SMALL_BELOW_M = 50_000.0      # a line shorter than this has villages and suburbs too, as does one with no towns
LOOKS, LOOK_M = 300, 250.0    # the route is looked at in this many places, or this far apart when it is short
SHORT_LOOKS = 3               # areas for fewer looks than this in a row are passed over
SIDE_M, SIDE_SHARE, SIDE_MOST_M = 300.0, 1 / 500, 2000.0   # how far to each side the areas are looked up
GUESSED = {"city": 100_000.0, "town": 5_000.0, "village": 500.0, "suburb": 300.0}   # no population known
LEAST_PLACE = 50.0            # any other kind
REACH = ((1_000_000, 15_000.0), (200_000, 10_000.0), (20_000, 6_000.0), (0, 3_000.0))   # a town is passed this near
AT_SHARE = 1 / 3              # nearer than this share of that, its side is not said
SAME_SHARE = 0.1              # a town this near an area of its name, as a share of the route, is not said as well
LISTED = 60                   # the most in the Information panel
FIRST_S = 3.0                 # a drive first says the way it sets off
LATE_S = 2.0                  # something may be said this much late, to fit in after what is before it


@dataclass
class Mark:
    """One thing to say, and where on the main route."""
    along_m: float              # in metres along the main route, in its projection
    xy: tuple
    weight: float
    left: str                   # what is on each side; the same for an area gone into, or a town the route goes by
    right: str
    both: bool = False          # an area now on both sides that was on one
    place: str = ""             # a town, with its side when it is off the route
    side: int = 0               # -1 left, 1 right, 0 at it
    bearing: float = 0.0        # the compass direction of the left side, or of the town
    country: str = ""           # at the start: the country, when that is not what is said already

    def words(self, how: str) -> str:
        """In a "list", sides are compass directions; on a "drive", left and right; on a "trace", which is short, the
        names alone are said, as an area's neighbours are."""
        above = how == "list"
        if self.country and how != "trace" and self.left == self.right:
            return say("shape_mode.along.in_country", name=self.left, country=self.country)
        if self.place:
            if not self.side or how == "trace":
                return say("shape_mode.along.at", name=self.place)
            if above:
                return say("shape_mode.along.aside", name=self.place, direction=M._point(self.bearing, 8))
            return say("shape_mode.along.on_left" if self.side < 0 else "shape_mode.along.on_right", name=self.place)
        if self.left == self.right:
            return say("shape_mode.along.both" if self.both and how != "trace" else "shape_mode.along.at", name=self.left)
        if how == "trace":
            return say("shape_mode.along.two", left=self.left, right=self.right)
        if above:
            return say("shape_mode.along.sides_above", left=self.left, left_way=M._point(self.bearing, 8),
                       right=self.right, right_way=M._point(self.bearing + 180.0, 8))
        return say("shape_mode.along.sides", left=self.left, right=self.right)


def settled(states: list) -> list[tuple[int, object]]:
    """The runs of equal states, as (first look, state), those too short to matter given to what is before them."""
    runs = []
    for i, state in enumerate(states):
        if runs and runs[-1][1] == state:
            runs[-1][2] += 1
        else:
            runs.append([i, state, 1])
    out = []
    for first, state, count in runs:
        if state != (None, None) and (count >= SHORT_LOOKS or len(runs) == 1) and (not out or out[-1][1] != state):
            out.append((first, state))
    return out


def look(store, shape):
    """The marks along a line's main route, in its order: a generator that yields as it goes."""
    route, projection = shapely.LineString(shape.line.route), shape.projection
    looks = max(2, min(LOOKS, int(route.length / LOOK_M) + 1))
    at = np.linspace(0.0, route.length, looks)
    side = min(max(SIDE_M, SIDE_SHARE * route.length), SIDE_MOST_M, route.length / 20.0)

    def points(metres):
        return shapely.get_coordinates(shapely.line_interpolate_point(route, metres))

    xy = points(at)
    ahead = points(np.minimum(at + 2 * side, route.length)) - points(np.maximum(at - 2 * side, 0.0))
    ahead /= np.maximum(np.hypot(*ahead.T), 1e-9)[:, None]
    out_left = np.column_stack([-ahead[:, 1], ahead[:, 0]])
    bearings = np.degrees(np.arctan2(*out_left.T)) % 360.0
    layers = [layer for layer, _w in LEVELS]
    names: dict = {}
    seen = []                     # for each look, the areas on the left and on the right, by layer
    for i in range(looks):
        sides = []
        for way in (1.0, -1.0):
            lat, lon = projection.inverse(*(xy[i] + way * side * out_left[i]))
            found = {}
            for area in store.at(lat, lon, layers=layers):
                found.setdefault(area.layer, area.id)
                names[area.id] = area.name
            sides.append(found)
        seen.append(sides)
        yield
    marks, taken = [], []
    for layer, weight in LEVELS:
        states = []
        for left, right in seen:   # at sea or beyond the packs on one side, the other side is both
            a, b = left.get(layer), right.get(layer)
            states.append((a or b, b or a))
        before = None
        for k, (first, state) in enumerate(settled(states)):
            start = k == 0
            # One border is often a county's, a region's and a country's: the largest is said. At the start, the
            # smallest is: you are in Dorset, not only in the United Kingdom.
            if not start and any(abs(first - t) < SHORT_LOOKS for t in taken):
                before = state
                continue
            if start:
                marks = [m for m in marks if m.along_m > 0.0]
                first, weight_here = 0, LEVELS[0][1]
            else:
                taken.append(first)
                weight_here = weight
            (a, b), was = state, before or ()
            marks.append(Mark(float(at[first]), tuple(xy[first]), weight_here, names[a], names[b],
                              both=a == b and len(set(was)) == 2 and a in was, bearing=float(bearings[first])))
            if start and layer != LEVELS[0][0]:
                marks[-1].country = next((names[side[LEVELS[0][0]]] for side in seen[0] if LEVELS[0][0] in side), "")
            before = state
    towns = yield from _towns(store, route, projection, xy)
    # A town and its county can have one name, as Southampton and Budapest do: it is said once, where the area starts.
    for town in towns:
        area = next((m for m in marks if m.left == m.right == town.place
                     and abs(m.along_m - town.along_m) <= SAME_SHARE * route.length), None)
        if area is None:
            marks.append(town)
        else:
            area.weight = max(area.weight, town.weight)
    return sorted(marks, key=lambda m: (m.along_m, -m.weight))


def _towns(store, route, projection, xy):
    layers = {layer["id"] for pack in store.packs for layer in pack.layers}
    wanted = [layer for layer in (PLACES, SMALL_PLACES) if layer in layers]
    if PLACES in wanted and route.length > SMALL_BELOW_M:
        wanted = [PLACES]
    most = min(REACH[0][1], max(route.length / 4.0, 1000.0))
    best: dict = {}
    for first in range(0, len(xy) - 1, 5):
        here = xy[first:first + 6]
        (x0, y0), (x1, y1) = here.min(axis=0) - most, here.max(axis=0) + most
        x, y = np.linspace(x0, x1, 5), np.linspace(y0, y1, 5)
        lat, lon = projection.inverse_many(np.array([(a, b) for a in x for b in y]))
        off = (lon - projection.lon0 + 180.0) % 360.0 - 180.0
        west, east = ((projection.lon0 + v + 180.0) % 360.0 - 180.0 for v in (off.min(), off.max()))
        for layer in wanted:
            for area, town_lat, town_lon in store.points_by_box(float(lat.min()), west, float(lat.max()), east, layer):
                if area.id not in best and area.name:
                    best[area.id] = (area, projection.forward(np.array([[town_lon, town_lat]]))[0])
        yield
    out: dict = {}
    for area, town in best.values():
        kind = area.record.get("type")
        people = describer.population(area.record) or GUESSED.get(kind, LEAST_PLACE)
        reach = min(next(r for least, r in REACH if people >= least), most)
        point = shapely.Point(town)
        away = route.distance(point)
        if away > reach or (area.name in out and out[area.name].weight >= people):
            continue
        along = float(route.project(point))
        on = np.array(route.interpolate(along).coords[0])
        a, b = (np.array(route.interpolate(min(max(along + d, 0.0), route.length)).coords[0]) for d in (-away, away))
        way, off = b - a, town - on
        turn = way[0] * off[1] - way[1] * off[0]
        side = 0 if away <= AT_SHARE * reach else -1 if turn > 0 else 1
        out[area.name] = Mark(along, tuple(on), float(people), "", "", place=area.name, side=side,
                              bearing=math.degrees(math.atan2(*off)) % 360.0)
    return list(out.values())


def seconds(text: str, rate: float) -> float:
    """How long a sentence takes to say, with the pause after it."""
    return (D.WORDS_START_S + D.WORDS_LETTER_S * len(text)) / max(0.5, rate) + D.SENTENCE_PAUSE_S


def plan(wanted: list[tuple[float, float, str]], length_s: float, rate: float, first_s: float) -> list[tuple]:
    """What to say, as (when, text) in order, from (when, weight, text): the weightiest first, each where it is or up
    to LATE_S late, none over another. What is near the end is said a little before, to be heard by then."""
    said: list[tuple[float, float, str]] = []
    for when, _weight, text in sorted(wanted, key=lambda w: (-w[1], w[0])):
        takes = seconds(text, rate)
        start = usual = max(min(when, length_s - takes), first_s)
        for a, b, _t in sorted(said):
            if start < b and a < start + takes:
                start = b
        if start - usual <= LATE_S and start + takes <= max(length_s, usual + takes):
            said.append((start, start + takes, text))
    return [(a, text) for a, _b, text in sorted(said)]


class RouteCommands:
    """What a line passes, for ShapeCommands."""

    def _shape_along_start(self, r) -> None:
        """Once a line's measures are known, look along it in the background; shape mode has spoken already."""
        s = self.shape
        if s.line and s.along is None and s.shape is not None and s.shape.parts:
            self._shape_job = {"shape": True, "gen": s.gen, "run": look(self.store, s.shape), "along": True}
            r.background = True

    def _shape_along_done(self, marks):
        self.shape.along = marks
        return self.Response(panel_stale=True)

    def _shape_along_look(self, back_m: float = 0.0) -> None:
        """What the drive or the trace has come to since the last look, to be said."""
        s = self.shape
        drive = s.drive
        if not s.along:
            return
        speed = self._shape_drive_speed(drive.length_m)
        rate = self.settings["voice_rate"] / 100.0
        key = (id(drive.along), len(s.along), speed, rate, drive.view)
        if drive.plan is None or drive.plan[0] != key:
            first_s = 0.0 if self._shape_traces() else FIRST_S
            wanted = [(at / speed, m.weight, m.words("trace" if self._shape_traces() else "drive")) for m, at in self._shape_along_on(drive)]
            drive.plan = (key, plan(wanted, drive.length_m / speed, rate, first_s))
        now = max(0.0, drive.at_m - back_m) / speed
        before = drive.looked_s if drive.looked_s is not None else now if now > 0 else -1.0
        drive.to_say += [text for when, text in drive.plan[1] if before < when <= now]
        drive.looked_s = now

    def _shape_along_on(self, drive) -> list[tuple]:
        """The marks on this drive's own points, as (mark, how far along it): a drive is less detailed than the main
        route, and a trace closer in has only the stretches of it in view."""
        line = shapely.LineString(drive.xy)
        flat = np.append(0.0, np.cumsum(np.hypot(*np.diff(drive.xy, axis=0).T)))
        points = shapely.points([m.xy for m in self.shape.along])
        at = shapely.line_locate_point(line, points)
        if drive.view is None:
            return list(zip(self.shape.along, np.interp(at, flat, drive.along).tolist()))
        # A trace's stretches are joined by straight steps that are not route: on one of those, it is not in view.
        near = D.DETAIL_PIXELS * 2.0 * self.shape.across_m(self.map_size[0]) / max(self.map_size[0], 1)
        k = np.clip(np.searchsorted(flat, at, side="right") - 1, 0, len(flat) - 2)
        keep = (shapely.distance(line, points) <= near) & (drive.along[k + 1] > drive.along[k])
        return [(m, float(a)) for m, a, yes in zip(self.shape.along, np.interp(at, flat, drive.along), keep) if yes]

    def _shape_along_item(self) -> dict | None:
        """The Measures group's item of what the main route passes, opening to them in order."""
        s = self.shape
        if not s.line or not s.shape:
            return None
        title = say("shape_mode.along.title")
        if s.along is None:
            return {"id": "shape:measure:along", "label": say("shape_mode.along.working"), "level": 1, "name": title,
                    "distance_m": 0.0, "bearing_deg": 0.0}
        if not s.along:
            return None
        least = sorted((m.weight for m in s.along), reverse=True)[:LISTED][-1]
        listed = [m for m in s.along if m.weight >= least][:LISTED]
        lines = [say("shape_mode.along.item", distance=words.distance_text(m.along_m, self._units()),
                     what=m.words("list")) if m.along_m >= 1.0 else say("shape_mode.along.start", what=m.words("list"))
                 for m in listed]
        return {"id": "shape:measure:along", "label": self._count_label(title, lines), "level": 1, "name": title,
                "distance_m": 0.0, "bearing_deg": 0.0, "expandable": True,
                "children": [{"id": f"shape:measure:along:{i}", "label": text, "level": 2, "name": text,
                              "distance_m": 0.0, "bearing_deg": 0.0} for i, text in enumerate(lines)]}
