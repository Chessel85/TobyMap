"""Shape mode's state and work (P6-T26; TCH-5, DP331 to DP334).

The session holds one ShapeMode while shape mode is on. It keeps the area, what the measures are worked out on,
the measures once worked out, and the view's own camera: shape mode never moves you, so leaving it is back where
you were. The camera starts on the whole area, at the scale that shows all of it (DP331), north at the top (DP332).

The measures are worked out by work(), a generator that yields between its stages (reading the outline, each
neighbour, joining the parts, measuring), so the session can run it at once for a small area and hand the rest to
the shell's background worker for a large one, as the search along a move's path is (P2-T5, P4-T17bf).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from types import SimpleNamespace

from mapcore.geo import geodesy
from mapcore.render.scene import ZOOM_RADIUS_PX
from mapcore.shape import measures as M

READ_SHARE = 1 / 1000        # the outline is read at this share of the long side (P6-T25c), finer than the measures
FIT_MARGIN = 1.15            # the whole area fills the window with this much room round it
ZOOM_FACTOR = 2.0            # each zoom key halves or doubles the view
PAN_SHARE = 0.25             # each move is a quarter of the view
CLOSEST_ZOOM_M = 100.0
WIDEST_ZOOM_M = geodesy.R_MEAN_M * math.pi / 2   # the whole hemisphere
WAIT_S = 0.4                 # longer than this, and the rest of the work is done in the background (P6-T25c)
NAMED_PARTS = 200            # the largest this many parts are named, as many as the Parts group lists (P6-T30)
NAME_LAYERS = ("islands", "regions", "counties")   # a part takes its name from one of these, islands first
NAME_SIZE = 2.0              # ... when that area is within this many times the part's size, either way


def box_centre(bbox) -> tuple[float, float]:
    """The middle of a box (west, south, east, north), the short way round across the 180 degree line."""
    west, south, east, north = (float(v) for v in bbox)
    span = east - west
    if span < 0:
        span += 360.0
    return (south + north) / 2.0, geodesy.wrap_lon(west + span / 2.0)


def long_estimate_m(bbox) -> float:
    width, height = geodesy.box_size_m(bbox)
    return max(width, height, 1.0)


def work(store, area, shape: M.Shape | None, choice: str, part: int | None):
    """The measures of the area, in stages: a generator that yields between them and returns (shape, measures).
    A shape already joined is measured again with the new choice of parts only."""
    if shape is None:
        tolerance = long_estimate_m(area.record["bbox"]) * READ_SHARE
        geoms, _tol = store.outline(area, tolerance)
        yield
        neighbours = []
        for identifier, _km in store.relationships(area.id).get("next", ()):
            other = store.feature(identifier)
            if other is not None and other.layer == area.layer and other.record.get("bbox") is not None:
                neighbours.extend(store.outline(other, tolerance)[0])
                yield
        shape = M.prepare(geoms, neighbours)
        yield
        yield from name_parts(store, area, shape.parts[:NAMED_PARTS])
    return shape, M.measure(shape, choice, part)


def name_parts(store, area, parts):
    """Name each part after the island, region or county it is (P6-T30): the area of those layers at a point inside
    the part, other than the area itself, whose size is within NAME_SIZE times the part's, islands first, then the
    smallest. Kodiak Island and Alaska in the United States; Skye and Lewis in Scotland. A part with no such area,
    such as the lower 48 states, keeps no name: shape mode calls the largest "the mainland". A generator that
    yields every few parts."""
    for k, p in enumerate(parts):
        if k and k % 20 == 0:
            yield
        try:
            found = store.at(p.lat, p.lon, layers=list(NAME_LAYERS))
        except Exception:   # a damaged record or a layer the pack lacks: the part keeps no name
            continue
        fits = [a for a in found if a.id != area.id and a.layer in NAME_LAYERS and a.area_km2
                and 1.0 / NAME_SIZE <= a.area_km2 / max(p.area_km2, 1e-9) <= NAME_SIZE]
        if fits:
            fits.sort(key=lambda a: (NAME_LAYERS.index(a.layer), a.area_km2))
            p.name = fits[0].name


@dataclass
class ShapeMode:
    """Shape mode for one area. gen tells a background job worked out for an earlier choice, or an earlier
    visit to shape mode, from this one."""
    area: object
    gen: int
    lat: float = 0.0              # the camera
    lon: float = 0.0
    zoom_m: float = 1000.0
    fit_zoom_m: float = 1000.0
    choice: str = "whole"
    part: int | None = None
    shape: M.Shape | None = None
    measures: M.Measures | None = None
    described: list = field(default_factory=list)
    run: object = None            # the work under way, a generator, or None
    panel_shown: bool = True
    row: int | None = None        # the scan row last played, from 1 at the top (P6-T27)
    land: object = None           # the chosen parts' land prepared for the scan and the drawing, made when first needed
    land_lat_lon: object = None   # its points in latitude and longitude, for its box on screen (P6-T30)
    heading: float = 0.0          # the way the top of the view faces: 0 north at the top, else turned (P6-T28)
    fitted: bool = True           # the view shows the whole area, as fit left it, not zoomed or moved since
    box: tuple | None = None      # the box round the parts chosen (P6-T30); None for the whole area's own box

    @property
    def bbox(self):
        """The box the view is fitted to and moves within: the chosen parts', else the area's (P6-T30)."""
        return self.box if self.box is not None else self.area.record["bbox"]

    @property
    def working(self) -> bool:
        return self.run is not None

    def fit(self, width: int, height: int) -> None:
        """The camera on the whole area, at the scale that shows all of it, in a window this size (DP331). A
        turned view is fitted on the rotated rectangle of the parts measured, its long side across (P6-T28)."""
        bbox = self.bbox
        m = self.measures
        if self.heading and m is not None:
            self.lat, self.lon = m.centre_lat, m.centre_lon
            w_m, h_m = m.long_m, m.short_m
        else:
            self.lat, self.lon = box_centre(bbox)
            w_m, h_m = geodesy.box_size_m(bbox)
        self.fitted = True
        width, height = max(width, 1), max(height, 1)
        zoom = FIT_MARGIN * max(w_m * ZOOM_RADIUS_PX / width, h_m * ZOOM_RADIUS_PX / height, CLOSEST_ZOOM_M)
        self.fit_zoom_m = self.zoom_m = min(zoom, WIDEST_ZOOM_M)

    def across_m(self, width: int) -> float:
        """How far the view reaches from its left edge to its right."""
        return self.zoom_m * max(width, 1) / ZOOM_RADIUS_PX

    def zoom(self, factor: float) -> bool:
        """Zoom by factor, as far as CLOSEST_ZOOM_M in and twice the whole area out. False at either end."""
        new = min(max(self.zoom_m * factor, CLOSEST_ZOOM_M), min(self.fit_zoom_m * ZOOM_FACTOR, WIDEST_ZOOM_M))
        if abs(new - self.zoom_m) < 1e-6:
            return False
        self.zoom_m = new
        self.fitted = False
        return True

    def pan(self, bearing: float, width: int) -> bool:
        """Move the view a quarter of its width towards bearing, never with its middle beyond the area's box.
        The bearing is from the top of the view, so in a turned view up is up on the screen. False when it
        cannot move that way."""
        west, south, east, north = (float(v) for v in self.bbox)
        dist = PAN_SHARE * self.across_m(width)
        moved = geodesy.step_heading(self.lat, self.lon, (bearing + self.heading) % 360.0, dist)
        lat, lon = moved.lat, moved.lon
        lat = min(max(lat, south), north)
        if west <= east:
            lon = min(max(lon, west), east)
        elif not (lon >= west or lon <= east):   # a box across the 180 degree line: the nearer side
            lon = west if abs(geodesy.wrap_lon(lon - west)) < abs(geodesy.wrap_lon(lon - east)) else east
        if abs(lat - self.lat) < 1e-9 and abs(geodesy.wrap_lon(lon - self.lon)) < 1e-9:
            return False
        self.lat, self.lon = lat, lon
        self.fitted = False
        return True

    def camera(self):
        """The camera as the scene builder reads a place: lat, lon, zoom_m, heading and orientation."""
        return SimpleNamespace(lat=self.lat, lon=self.lon, zoom_m=self.zoom_m, heading=self.heading,
                               orientation="free" if self.heading else "north-fixed")
