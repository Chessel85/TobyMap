"""Roaming in shape mode (P6-T45; TCH-5, TCH-1, AD-10): the raster scan by hand.

The map stays still and you move a cursor about the screen, the roaming cursor: the arrow keys and the number pad's
digits, 7 up and to the left, 9 up and to the right, and so on. Each move plays the scan's own sound for the point the
cursor is at: the land tone as for a cell that is all land, or the outside tone, from where the point is across the
screen, and a little higher towards the top, as the scan's rows are. So you can feel along an edge.

ShapeCommands takes these in as a mixin.
"""
from __future__ import annotations

import numpy as np
import shapely

from mapcore.describe import say
from mapcore.shape import scan as S

ASSERTIVE = "assertive"
STEPS = 50        # moves from the left of the screen to the right; a move up or down is the same distance on screen
# Each command's move: across and down the screen. The number pad's are named by their digits.
ARROWS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
PAD = {7: (-1, -1), 8: (0, -1), 9: (1, -1), 4: (-1, 0), 6: (1, 0), 1: (-1, 1), 2: (0, 1), 3: (1, 1)}


def pitch(down: float) -> float:
    """The pitch at this share of the way down the screen: the scan's half octave from its top row to its bottom."""
    return float(2.0 ** (S.ROW_SPAN_OCTAVES * (0.5 - down)))


class RoamCommands:
    """The roaming part of ShapeCommands."""

    def _roam_handlers(self) -> dict:
        h = {f"shape.roam_{word}": (lambda a_=across, d=down, **a: self._shape_roam_move(a_, d))
             for word, (across, down) in ARROWS.items()}
        h.update({f"shape.roam_pad_{n}": (lambda a_=across, d=down, **a: self._shape_roam_move(a_, d))
                  for n, (across, down) in PAD.items()})
        return h

    def _shape_roams(self) -> bool:
        return self.shape is not None and self.settings["shape_listen"] == "roam"

    # Where the cursor is --------------------------------------------------------------------------------------------

    def _shape_roam_at(self) -> tuple[float, float]:
        """The cursor, in pixels from the left and the top of the window; the middle at first. When the view has
        changed since it last moved, it is at the same place on the ground, or at the side of the screen nearest it."""
        s = self.shape
        w, h = max(self.map_size[0], 1), max(self.map_size[1], 1)
        if s.roam is None:
            return w / 2.0, h / 2.0
        x, y, view, size = s.roam
        now = self._shape_roam_view()
        if view == now and size == (w, h):
            return x, y
        ground = self._shape_roam_ground()
        at = None if ground is None else self._shape_roam_screen(now, ground, w, h)
        if at is None:   # off the globe: the same place on the screen
            at = x * w / size[0], y * h / size[1]
        return min(max(at[0], 0.0), float(w)), min(max(at[1], 0.0), float(h))

    def _shape_roam_view(self):
        from mapcore.render.scene import view_for

        return view_for(self.shape.camera(), max(self.map_size[0], 1), max(self.map_size[1], 1), heading_up=True)

    def _shape_roam_ground(self) -> tuple[float, float] | None:
        """The cursor's (lat, lon), in the view it last moved in; None off the globe, or before it has moved."""
        from mapcore.render import globe

        if self.shape.roam is None:
            return None
        x, y, view, (w, h) = self.shape.roam
        return globe.from_screen(view, w, h, x, y)

    @staticmethod
    def _shape_roam_screen(view, ground, w, h) -> tuple[float, float] | None:
        """A (lat, lon) in pixels on the screen of this view, or None beyond the globe's edge."""
        from mapcore.render import globe

        px, py, depth = globe.project_points(view, np.array([ground[0]]), np.array([ground[1]]))
        if depth[0] < 0:
            return None
        r = globe._radius(view, w, h)
        return float(w / 2 + r * px[0]), float(h / 2 - r * py[0])

    def _shape_roam_grid(self) -> None:
        """After a step closer, to the grid position the cursor is in, not the middle one, so you can go closer in to
        the edge you are on. The grid is cut on the view on arrival, so that is where the cursor is looked for."""
        from types import SimpleNamespace

        from mapcore.render.scene import view_for

        s = self.shape
        ground = self._shape_roam_ground()
        if ground is None or s.arrival is None:
            return
        w, h = max(self.map_size[0], 1), max(self.map_size[1], 1)
        lat, lon, zoom_m = s.arrival
        arrival = SimpleNamespace(lat=lat, lon=lon, zoom_m=zoom_m, heading=s.heading,
                                  orientation="free" if s.heading else "north-fixed")
        at = self._shape_roam_screen(view_for(arrival, w, h, heading_up=True), ground, w, h)
        if at is not None:
            n = s.grid_size
            s.grid_col = min(max(int(n * at[0] / w), 0), n - 1)
            s.grid_row = min(max(int(n * at[1] / h), 0), n - 1)

    def _shape_roam_mark(self) -> tuple[float, float] | None:
        """The cursor's (lat, lon) in the view as it is, for the ring drawn there; None when not roaming."""
        from mapcore.render import globe

        if not self._shape_roams():
            return None
        return globe.from_screen(self._shape_roam_view(), *self.map_size, *self._shape_roam_at())

    # Moving and hearing it ------------------------------------------------------------------------------------------

    def _shape_roam_not_ready(self):
        s = self.shape
        if s.working or s.shape is None:
            return self._shape_not_ready()
        if self.settings["mute"]:
            return self.Response().speak(say("shape_mode.roam.muted"), ASSERTIVE)
        return None

    def _shape_roam_move(self, across: int, down: int):
        if not self._shape_roams():
            return self.Response()
        not_ready = self._shape_roam_not_ready()
        if not_ready is not None:
            return not_ready
        s = self.shape
        w, h = float(max(self.map_size[0], 1)), float(max(self.map_size[1], 1))
        x, y = self._shape_roam_at()
        step = w / STEPS
        to_x, to_y = min(max(x + across * step, 0.0), w), min(max(y + down * step, 0.0), h)
        if abs(to_x - x) < 0.01 and abs(to_y - y) < 0.01:   # nowhere to go; a diagonal move slides along the side
            side = s.grid_side(across, 0) if across else s.grid_side(0, down)
            return self.Response().speak(say("shape_mode.roam.edge", side=say(f"shape_mode.sides.{side}")), ASSERTIVE)
        s.roam = (to_x, to_y, self._shape_roam_view(), (int(w), int(h)))
        return self._shape_roam_play(self.Response(redraw=True))

    def _shape_roam_again(self):
        """Space: the sound where the cursor is, again."""
        return self._shape_roam_not_ready() or self._shape_roam_play(self.Response())

    def _shape_roam_on_land(self, x: float, y: float) -> bool:
        from mapcore.render import globe

        at = globe.from_screen(self._shape_roam_view(), *self.map_size, x, y)
        if at is None:
            return False
        px, py = self.shape.shape.projection.forward(np.array([[at[1], at[0]]]))[0]
        return bool(shapely.contains_xy(self._shape_scan_land(), px, py))

    def _shape_roam_play(self, r):
        """The scan's tone for where the cursor is, in place of one still playing."""
        from mapcore.sound.scene import place

        x, y = self._shape_roam_at()
        sound = S.LAND if self._shape_roam_on_land(x, y) else S.OUTSIDE
        r.sweep = []
        self.shape.playing = None
        if self.earcon_on(sound):
            direction = -S.PAN_DEG + 2.0 * S.PAN_DEG * x / max(self.map_size[0], 1)
            placed = place(sound, direction % 360.0, 0.0, 0.0, 1.0, self.curve(), self.settings["sound_mode"]).to_dict()
            placed["file"] = self.earcon_file(sound)
            placed["gain"] *= placed["file"]["gain"]
            placed["pitch"] = float(placed["pitch"] * pitch(y / max(self.map_size[1], 1)))
            placed["at_s"] = 0.0
            r.sweep = [placed]
        return r
