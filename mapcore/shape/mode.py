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

import numpy as np

from mapcore.geo import geodesy
from mapcore.render.scene import ZOOM_RADIUS_PX
from mapcore.shape import line as L
from mapcore.shape import measures as M

READ_SHARE = 1 / 1000        # the outline is read at this share of the long side (P6-T25c), finer than the measures
FIT_MARGIN = 1.15            # the whole area fills the window with this much room round it
GRID_STEP = 3                # each step down in scale divides the shape grid into thirds each way (P6-T32)
GRID_CLOSEST_M = 50.0        # no finer grid than this scale, so the closest is about 100 metres
CLOSEST_ZOOM_M = 100.0
WIDEN_FROM, WIDEN_MOST = 1.02, 3.0   # a grid position's scale is widened by this much at least, and at most (P6-T46)
WIDEST_ZOOM_M = geodesy.R_MEAN_M * math.pi / 2   # the whole hemisphere
LONG_LINE_M = 200_000.0      # a line this long is read in the background, as it is read in full (P6-T96)
WAIT_S = 0.4                 # longer than this, and the rest of the work is done in the background (P6-T25c)
HEAVY_POINTS = 20_000        # an outline of more points than this is never joined before the first words (P6-T34)
NAMED_PARTS = 200            # the largest this many parts are named, as many as the Parts group lists (P6-T30)
NAME_LAYERS = ("islands", "regions", "counties")   # a part takes its name from one of these, islands first
GROUP_LAYER = "island-groups"   # the parts are grouped by the groups of islands they are in (P6-T33)
NAME_SIZE = 2.0              # ... when that area is within this many times the part's size, either way
NAME_WHOLE = 1.1             # ... and no larger than this many times the whole area, as it would then hold it (P6-T49)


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


def work_line(store, area):
    """The measures of a road, a railway or a river (P6-T96), as work() gives an area's. It is read in full, as a
    pack holds a line at one detail only."""
    yield HEAVY if long_estimate_m(area.record["bbox"]) > LONG_LINE_M else None
    geoms, _tol = store.outline(area)
    yield
    shape = L.prepare(geoms, area.record.get("type") or "")
    yield
    return shape, L.measure(shape, 1000.0 * store.length_km(area))


def work(store, area, shape: M.Shape | None, choice: str, part: int | None):
    """The measures of the area, in stages: a generator that yields between them and returns (shape, measures).
    A shape already joined is measured again with the new choice of parts only."""
    if shape is None:
        tolerance = long_estimate_m(area.record["bbox"]) * READ_SHARE
        geoms, _tol = store.outline(area, tolerance)
        # A large outline, such as the United Kingdom's 270,000 points, takes seconds to join: said as heavy, so
        # the session hands it to the background at once and shape mode speaks first (P6-T34).
        yield HEAVY if _points(geoms) > HEAVY_POINTS else None
        neighbours, names = [], []
        for identifier, _km in store.relationships(area.id).get("next", ()):
            other = store.feature(identifier)
            if other is not None and other.layer == area.layer and other.record.get("bbox") is not None:
                found = store.outline(other, tolerance)[0]
                neighbours.extend(found)
                names.extend([other.name] * len(found))
                yield
        shape = M.prepare(geoms, neighbours, names)
        yield
        yield from name_parts(store, area, shape.parts[:NAMED_PARTS], shape)
        yield from group_rest(store, shape)
    return shape, M.measure(shape, choice, part)


HEAVY = "heavy"


def group_rest(store, shape):
    """The parts beyond the named ones put in the groups of islands they lie in (P6-T35): each group's outline
    read once and tested at every such part's point, so the Show group's tree holds every part. A generator."""
    import numpy as np
    import shapely

    from mapcore.shape.scan import join

    rest = shape.parts[NAMED_PARTS:]
    if not rest or not shape.groups:
        return
    xy = shape.projection.forward(np.array([[p.lon, p.lat] for p in rest]))
    for g in shape.groups:
        feature = store.feature(g.id) if g.id else None
        if feature is None:
            continue
        try:
            geoms, _tol = store.outline(feature, long_estimate_m(feature.record["bbox"]) * READ_SHARE)
        except Exception:   # a group the pack cannot read: it keeps the parts it has
            continue
        flat = [shapely.transform(q, shape.projection.forward) for q in geoms if q is not None and not q.is_empty]
        if not flat:
            continue
        outline = shapely.make_valid(join(flat))
        inside = shapely.contains_xy(outline, xy[:, 0], xy[:, 1])
        for p, yes in zip(rest, inside.tolist()):
            if yes:
                g.parts.append(p.number)
                g.area_km2 += p.area_km2
        yield


def _points(geoms) -> int:
    import shapely

    try:
        return int(sum(shapely.get_num_coordinates([g for g in geoms if g is not None])))
    except Exception:
        return 0


def name_parts(store, area, parts, shape=None):
    """Name each part after the island, region or county it is (P6-T30): the area of those layers at a point inside
    the part, other than the area itself, whose size is within NAME_SIZE times the part's, islands first, then the
    smallest. Kodiak Island and Alaska in the United States; Skye and Lewis in Scotland. A part with no such area,
    such as the lower 48 states, keeps no name: shape mode calls the largest "the mainland". Nor does an area larger
    than the whole one give its name, as Great Britain holds England and is not a part of it (P6-T49). The groups of islands
    at each part's point make the groups the Show group opens to (P6-T33), kept on the shape. A generator that
    yields every few parts."""
    in_groups: dict = {}
    outside: set = set()
    most = NAME_WHOLE * (shape.area_km2 if shape is not None else sum(p.area_km2 for p in parts))
    for k, p in enumerate(parts):
        if k and k % 20 == 0:
            yield
        try:
            found = store.at(p.lat, p.lon, layers=list(NAME_LAYERS) + [GROUP_LAYER])
        except Exception:   # a damaged record or a layer the pack lacks: the part keeps no name
            continue
        groups = [(a.id, a.name, a.area_km2) for a in found if a.layer == GROUP_LAYER and a.id != area.id]
        if k == 0:
            outside = {g[0] for g in groups}
        in_groups[p.number] = groups
        fits = [a for a in found if a.id != area.id and a.layer in NAME_LAYERS and a.area_km2
                and 1.0 / NAME_SIZE <= a.area_km2 / max(p.area_km2, 1e-9) <= NAME_SIZE
                and a.area_km2 <= most]
        if fits:
            fits.sort(key=lambda a: (NAME_LAYERS.index(a.layer), a.area_km2))
            p.name = fits[0].name
    if parts and shape is not None:
        shape.groups = M.make_groups(parts, in_groups, outside)


@dataclass
class ShapeMode:
    """Shape mode for one area. gen tells a background job worked out for an earlier choice, or an earlier
    visit to shape mode, from this one."""
    area: object
    gen: int
    line: bool = False            # a road, a railway or a river, not an area (P6-T96)
    along: list | None = None     # what a line's main route passes, once looked for (P6-T97)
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
    fitted: bool = True           # the view shows the whole area, as fit left it: the grid is 1 by 1
    arrival: tuple | None = None  # the view on arrival, (lat, lon, zoom_m), that the shape grid cuts up (P6-T32)
    level: int = 0                # the shape grid: GRID_STEP ** level positions each way
    grid_col: int = 0             # the view's grid position, from 0 at the left ...
    grid_row: int = 0             # ... and from 0 at the top of the screen
    fine: dict = field(default_factory=dict)   # the scan's land in view at a small scale, by grid position
    fine_tolerance: float = 0.0   # the tolerance the last of it was read at
    playing: dict | None = None   # the scan last played, its notes and when it started, for Ctrl+Space (P6-T35)
    paused: dict | None = None    # the scan paused, and how far it had gone, for Space and Page Down
    drive: object = None          # the drive round the edge (P6-T37), a mapcore.shape.drive.Drive, going or paused
    trace_whole: tuple | None = None   # tracing: a part, and its whole edge as a line (P6-T56)
    extent: tuple | None = None   # the land's box on the screen on arrival, in pixels: what the grid and the cells cut up
    roam: tuple | None = None     # the roaming cursor (P6-T46): its cell, what the cells were cut on, its (lat, lon)
    pulsing: bool = False         # the roaming cursor's pulsing sound is going (P6-T46)
    at_side: bool = False         # the key held has met a side, and the blocked sound has said so (P6-T49)
    bump: dict | None = None      # the blocked sound placed, to go out with the next response's pulse (P6-T49)
    edges: tuple | None = None    # the land's edges in view for the pulse, after the land and the view they are of
    tree: tuple | None = None     # the Show group's tree as last made, and what it was made for (P6-T35)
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

    # The shape grid (P6-T32) ------------------------------------------------------------------------------------

    @property
    def grid_size(self) -> int:
        return GRID_STEP ** self.level

    def grid_reset(self) -> None:
        self.level = self.grid_col = self.grid_row = 0

    def grid_in(self) -> bool:
        """One step down in scale, into the middle of the grid position: False at the closest."""
        if self.arrival is None or self.arrival[2] / GRID_STEP ** (self.level + 1) < GRID_CLOSEST_M:
            return False
        self.level += 1
        self.grid_col = self.grid_col * GRID_STEP + GRID_STEP // 2
        self.grid_row = self.grid_row * GRID_STEP + GRID_STEP // 2
        return True

    def grid_out(self) -> bool:
        """One step up in scale, to the grid position this one is in: False at the scale on arrival."""
        if self.level == 0:
            return False
        self.level -= 1
        self.grid_col //= GRID_STEP
        self.grid_row //= GRID_STEP
        return True

    def grid_move(self, across: int, down: int) -> bool:
        """One grid position across or down the screen: False at the edge of the grid."""
        col, row = self.grid_col + across, self.grid_row + down
        if not (0 <= col < self.grid_size and 0 <= row < self.grid_size):
            return False
        self.grid_col, self.grid_row = col, row
        return True

    def grid_side(self, across: int, down: int) -> str:
        return "left" if across < 0 else "right" if across > 0 else "top" if down < 0 else "bottom"

    def frame(self, width: int, height: int) -> tuple[float, float, float, float]:
        """The part of the window the scan and roaming cut into cells, (left, top, right, bottom) in pixels (P6-T46):
        the land's box on arrival, and at every grid position a box that size in the middle of the window, which is
        that position's own share of it. So a cell is always 3 by 3 cells one step closer in. The whole window
        before the land is known."""
        if self.extent is None:
            return 0.0, 0.0, float(max(width, 1)), float(max(height, 1))
        if self.level == 0:
            return self.extent
        x0, y0, x1, y1 = self.extent
        w, h = (x1 - x0) / 2.0, (y1 - y0) / 2.0
        return width / 2.0 - w, height / 2.0 - h, width / 2.0 + w, height / 2.0 + h

    def place(self, width: int, height: int) -> None:
        """The camera on the grid position: its middle is where that position's middle lies in the view on arrival,
        as drawn, so in a turned view the grid is on the screen and not along north (P6-T32)."""
        from mapcore.render import globe
        from mapcore.render.scene import view_for

        if self.arrival is None:
            return
        lat0, lon0, zoom0 = self.arrival
        if self.level == 0:
            self.lat, self.lon, self.zoom_m, self.fitted = lat0, lon0, zoom0, True
            return
        width, height = max(width, 1), max(height, 1)
        n = self.grid_size
        arrival = SimpleNamespace(lat=lat0, lon=lon0, zoom_m=zoom0, heading=self.heading,
                                  orientation="free" if self.heading else "north-fixed")
        view = view_for(arrival, width, height, heading_up=True)
        x0, y0, x1, y1 = self.extent or (0.0, 0.0, float(width), float(height))
        x, y = x0 + (x1 - x0) * (self.grid_col + 0.5) / n, y0 + (y1 - y0) * (self.grid_row + 0.5) / n
        at = None
        for pull in (1.0, 0.9, 0.75, 0.5, 0.25, 0.0):   # a corner off the globe: the nearest point on it
            at = globe.from_screen(view, width, height, width / 2 + pull * (x - width / 2),
                                   height / 2 + pull * (y - height / 2))
            if at is not None:
                break
        self.lat, self.lon = at if at is not None else (lat0, lon0)
        self.zoom_m = zoom0 / n
        self.fitted = self.level == 0
        # In a very large area the ground near its sides is seen aslant on arrival, so face on it is wider than the
        # view: strips between grid positions were in none of them (P6-T46). The scale is widened to hold it all.
        rim = [(x + (x1 - x0) * i / (4 * n), y + (y1 - y0) * j / (4 * n)) for i in range(-2, 3) for j in range(-2, 3)
               if 2 in (abs(i), abs(j))]
        seen = [p for p in (globe.from_screen(view, width, height, px, py) for px, py in rim) if p is not None]
        if not seen:
            return
        now = view_for(self.camera(), width, height, heading_up=True)
        px, py, depth = globe.project_points(now, np.array([p[0] for p in seen]), np.array([p[1] for p in seen]))
        front = depth >= 0
        if front.any():
            r = globe._radius(now, width, height)
            needs = max(float(np.abs(px[front]).max()) * 2 * r / (x1 - x0), float(np.abs(py[front]).max()) * 2 * r / (y1 - y0))
            if needs > WIDEN_FROM:
                self.zoom_m *= min(needs, WIDEN_MOST)

    def camera(self):
        """The camera as the scene builder reads a place: lat, lon, zoom_m, heading and orientation."""
        return SimpleNamespace(lat=self.lat, lon=self.lon, zoom_m=self.zoom_m, heading=self.heading,
                               orientation="free" if self.heading else "north-fixed")
