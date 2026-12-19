"""The map window as a test of where things are (P4-T17az, NAV-13, INF-3, DP230).

Nearby and Contained by list only what has some part in the map window, the part of the globe drawn in the map
region, on the map's own projection (globe.py): the window's size, the scale and, with heading-up, its turn. A
feature counts when any part of it is in the window.

The tests, cheapest first, so most features need no shape read:

* inner_m: the ground distance from the centre to the nearest edge of the window. A feature whose nearest point is
  nearer than that is in the window.
* contains(lat, lon): whether a point is in the window, by projecting it.
* boxes and box_may_meet(bbox): the window's reach in latitude and longitude, a little wider than it, so a feature
  whose bounding box misses them is not in the window.
* meets(shapes): the exact test, the feature's shapes projected and met with the window's outline.

reach_m, the ground distance to the window's farthest corner, or to the horizon when the corners are off the globe,
is how far the search for features goes.
"""
from __future__ import annotations

import math

import numpy as np

from mapcore.geo import geodesy
from mapcore.render import globe

MARGIN = 0.01        # the share by which reach_m is widened and inner_m narrowed: the window is on the sphere, distances
                     # on the ellipsoid, which differ by up to half of one percent
EDGE_SAMPLES = 64    # points along each edge of the window, to find its reach in latitude and longitude
BOX_PAD = 0.02       # the share of its span by which that reach is widened, as the edges curve between the samples


class Window:
    """The map window of a view of width by height pixels (globe.View)."""

    def __init__(self, view: globe.View, width: float, height: float):
        self.view = view
        r = globe._radius(view, width, height)
        self.hx, self.hy = width / 2 / r, height / 2 / r   # the half sides, as shares of the globe's radius
        self._frame = globe._frame(view)
        corner = math.hypot(self.hx, self.hy)
        self.on_globe = corner <= 1.0   # the whole window is on the globe, with no horizon in it
        self.reach_m = math.asin(min(1.0, corner)) * geodesy.R_MEAN_M * (1 + MARGIN)
        self.inner_m = math.asin(min(1.0, self.hx, self.hy)) * geodesy.R_MEAN_M * (1 - MARGIN)
        self.boxes = self._lat_lon_boxes()
        self._outline = None

    @classmethod
    def of(cls, world, width: float, height: float, heading_up: bool = False) -> "Window":
        """The window for the world's location and scale, as the map draws it (scene.view_for)."""
        from mapcore.render import scene

        return cls(scene.view_for(world, width, height, heading_up), width, height)

    def _project(self, lat, lon):
        east, north, forward = self._frame
        xyz = globe.unit_vectors(np.atleast_1d(np.asarray(lat, float)), np.atleast_1d(np.asarray(lon, float)))
        return xyz @ east, xyz @ north, xyz @ forward

    def contains(self, lat: float, lon: float) -> bool:
        x, y, depth = self._project(lat, lon)
        return bool(depth[0] >= 0.0 and abs(x[0]) <= self.hx and abs(y[0]) <= self.hy)

    def _lat_lon_boxes(self) -> list[tuple[float, float, float, float]]:
        """The window's reach as boxes (west, south, east, north), none across the 180 degree line."""
        t = np.linspace(-1.0, 1.0, EDGE_SAMPLES)
        hx, hy = self.hx, self.hy
        xs = np.concatenate([t * hx, t * hx, np.full_like(t, -hx), np.full_like(t, hx)])
        ys = np.concatenate([np.full_like(t, -hy), np.full_like(t, hy), t * hy, t * hy])
        if not self.on_globe:   # the horizon where it is in the window
            a = np.linspace(0.0, 2 * math.pi, 8 * EDGE_SAMPLES, endpoint=False)
            xs, ys = np.concatenate([xs, np.cos(a)]), np.concatenate([ys, np.sin(a)])
        keep = (xs * xs + ys * ys <= 1.0) & (np.abs(xs) <= hx + 1e-12) & (np.abs(ys) <= hy + 1e-12)
        xs, ys = xs[keep], ys[keep]
        east, north, forward = self._frame
        depth = np.sqrt(np.clip(1.0 - xs * xs - ys * ys, 0.0, 1.0))
        p = xs[:, None] * east + ys[:, None] * north + depth[:, None] * forward
        lats = np.degrees(np.arcsin(np.clip(p[:, 2], -1.0, 1.0)))
        offsets = (np.degrees(np.arctan2(p[:, 1], p[:, 0])) - self.view.lon + 180.0) % 360.0 - 180.0
        south, north_ = float(lats.min()), float(lats.max())
        pad = BOX_PAD * (north_ - south) + 1e-6
        south, north_ = max(-90.0, south - pad), min(90.0, north_ + pad)
        poles = [self.contains(90.0, 0.0), self.contains(-90.0, 0.0)]
        if poles[0]:
            north_ = 90.0
        if poles[1]:
            south = -90.0
        low, high = float(offsets.min()), float(offsets.max())
        pad = BOX_PAD * (high - low) + 1e-6
        low, high = low - pad, high + pad
        if any(poles) or high - low >= 360.0:
            return [(-180.0, south, 180.0, north_)]
        west, east_ = geodesy.wrap_lon(self.view.lon + low), geodesy.wrap_lon(self.view.lon + high)
        if west <= east_:
            return [(west, south, east_, north_)]
        return [(west, south, 180.0, north_), (-180.0, south, east_, north_)]

    def box_may_meet(self, bbox) -> bool:
        """Whether a bounding box (west, south, east, north; west greater than east across the 180 degree line) may
        reach into the window: False only when it surely does not."""
        west, south, east, north = bbox
        spans = [(west, east)] if west <= east else [(west, 180.0), (-180.0, east)]
        for w, s, e, n in self.boxes:
            if south > n or north < s:
                continue
            if any(x0 <= e and x1 >= w for x0, x1 in spans):
                return True
        return False

    def meets(self, shapes) -> bool:
        """Whether any of the shapes, in longitude and latitude, has some part in the window. Each is projected as
        the map projects it: a point on the far side of the globe is put at the horizon, in its own direction."""
        import shapely

        if not shapes:
            return False
        if self._outline is None:
            outline = shapely.box(-self.hx, -self.hy, self.hx, self.hy)
            if not self.on_globe:
                outline = outline.intersection(shapely.Point(0.0, 0.0).buffer(1.0, 64))
            shapely.prepare(outline)
            self._outline = outline
        # Long straight edges, such as a pack tile's box a feature covers, curve on the globe: cut into lengths of
        # about a fiftieth of the window's reach before they are projected.
        step = max(1e-4, math.degrees(self.reach_m / geodesy.R_MEAN_M) / 50.0)

        def project(coords: np.ndarray) -> np.ndarray:
            x, y, depth = self._project(coords[:, 1], coords[:, 0])
            behind = depth < 0.0
            if behind.any():
                length = np.hypot(x[behind], y[behind])
                length[length == 0.0] = 1.0
                x[behind], y[behind] = x[behind] / length, y[behind] / length
            return np.column_stack([x, y])

        for shape in shapes:
            if shape is None or shape.is_empty:
                continue
            if shapely.get_type_id(shape) not in (0, 4):   # not a point or points
                try:
                    shape = shapely.segmentize(shape, step)
                except shapely.errors.GEOSException:
                    pass   # a part of one point, as some GEOS builds refuse (Pyodide, Canada): tested as it is
            try:
                if self._outline.intersects(shapely.transform(shape, project)):
                    return True
            except shapely.errors.GEOSException:
                return True   # a shape folded over the horizon that cannot be tested: kept, as it reaches it

        return False
