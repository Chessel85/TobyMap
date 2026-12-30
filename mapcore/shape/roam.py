"""Roaming in shape mode (P6-T45, P6-T46 to P6-T50; TCH-5, TCH-1, AD-10): the raster scan by hand.

The map stays still and you move a cursor about it, the roaming cursor, one scan cell at a time: the arrow keys and
the number pad's digits, 7 up and to the left, 9 up and to the right, and so on. The cells are the raster scan's own
(ShapeMode.frame, the settings' columns across and rows down), so both sound the same at the same place.

What is heard is a setting: the land tone for the point at the cell's middle, or for any land in the cell, or the
scan's own tone, higher the more of the cell is land and low with none. How is another: a beep for each move, or a
sound that goes on, pulsing faster near an edge. Off the land both play the low tone, and at a side the
blocked sound plays, in place of the beep or of one pulse (P6-T47 to P6-T50). The pulse is the session's one beat, which the orientation beacon has at other
times, so the shells play it as they do the beacon.

A key held moves on the session's own hold clock: after HOLD_WAIT_S, then at the setting's rate (P6-T47, P6-T48).

ShapeCommands takes these in as a mixin.
"""
from __future__ import annotations

import numpy as np
import shapely

from mapcore.describe import say
from mapcore.shape import scan as S

ASSERTIVE = "assertive"
# Each command's move: across and down the screen. The number pad's are named by their digits.
ARROWS = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
PAD = {7: (-1, -1), 8: (0, -1), 9: (1, -1), 4: (-1, 0), 6: (1, 0), 1: (-1, 1), 2: (0, 1), 3: (1, 1)}
HOLD_WAIT_S = 0.2       # from a press to the first repeat, so a tap moves one cell; no shorter than one move
PULSE_FAR_S = 0.45      # from one pulse to the next, away from any edge
PULSE_NEAR_S = 0.12     # ... and on an edge: no shorter than the lowest land tone lasts, so none is cut off
PULSE_REACH = 0.15      # the pulse quickens within this share of the longer side of the land's box on screen


def pulse_s(distance: float, reach: float) -> float:
    """Seconds between pulses this far from the nearest edge: steady beyond reach, then shorter by equal ratios."""
    near = min(max(distance / reach, 0.0), 1.0) if reach > 0 else 1.0
    return float(PULSE_NEAR_S * (PULSE_FAR_S / PULSE_NEAR_S) ** near)


class RoamCommands:
    """The roaming part of ShapeCommands."""

    def _roam_handlers(self) -> dict:
        moves = {f"shape.roam_{word}": way for word, way in ARROWS.items()}
        moves.update({f"shape.roam_pad_{n}": way for n, way in PAD.items()})
        return {name: (lambda name=name, way=way, repeat=False, **_a: self._shape_roam_key(name, way, repeat))
                for name, way in moves.items()}

    def _shape_roams(self) -> bool:
        return self.shape is not None and self.settings["shape_listen"] == "roam"

    # Where the cursor is --------------------------------------------------------------------------------------------

    def _shape_roam_view(self):
        from mapcore.render.scene import view_for

        return view_for(self.shape.camera(), max(self.map_size[0], 1), max(self.map_size[1], 1), heading_up=True)

    def _shape_roam_cell(self) -> tuple[int, int]:
        """The cursor's cell, (across, down) from 0 at the top left, where it starts. When the view or the cells have
        changed since, the cell its place on the ground is in now, or the nearest one at a side."""
        s = self.shape
        rows, columns = self._shape_rows(), self._shape_columns()
        key = (self._shape_roam_view(), tuple(self.map_size), s.frame(*self.map_size), rows, columns)
        if s.roam is None:
            return self._shape_roam_put(0, 0, key)
        col, row, had, ground = s.roam
        if had == key:
            return col, row
        at = None if ground is None else self._shape_roam_screen(key[0], ground)
        if at is None:   # off the globe: the same place on the screen
            return self._shape_roam_put(min(int((col + 0.5) * columns / had[4]), columns - 1),
                                        min(int((row + 0.5) * rows / had[3]), rows - 1), key)
        x0, y0, x1, y1 = key[2]
        to_col = int(np.floor(columns * (at[0] - x0) / (x1 - x0)))
        to_row = int(np.floor(rows * (at[1] - y0) / (y1 - y0)))
        if 0 <= to_col < columns and 0 <= to_row < rows:
            s.roam = (to_col, to_row, key, ground)   # its exact place is kept, so closer in and out again is no move
            return to_col, to_row
        return self._shape_roam_put(min(max(to_col, 0), columns - 1), min(max(to_row, 0), rows - 1), key)

    def _shape_roam_put(self, col: int, row: int, key=None) -> tuple[int, int]:
        """The cursor at the middle of this cell."""
        from mapcore.render import globe

        s = self.shape
        key = key or (self._shape_roam_view(), tuple(self.map_size), s.frame(*self.map_size), self._shape_rows(),
                      self._shape_columns())
        x, y = self._shape_roam_xy(col, row, key)
        s.roam = (col, row, key, globe.from_screen(key[0], *self.map_size, x, y))
        return col, row

    @staticmethod
    def _shape_roam_xy(col: int, row: int, key) -> tuple[float, float]:
        """The middle of a cell in pixels."""
        (x0, y0, x1, y1), rows, columns = key[2:5]
        return x0 + (col + 0.5) * (x1 - x0) / columns, y0 + (row + 0.5) * (y1 - y0) / rows

    def _shape_roam_ground(self) -> tuple[float, float] | None:
        """The cursor's (lat, lon); None off the globe."""
        self._shape_roam_cell()
        return self.shape.roam[3]

    def _shape_roam_screen(self, view, ground) -> tuple[float, float] | None:
        """A (lat, lon) in pixels on the screen of this view, or None beyond the globe's edge."""
        from mapcore.render import globe

        w, h = max(self.map_size[0], 1), max(self.map_size[1], 1)
        px, py, depth = globe.project_points(view, np.array([ground[0]]), np.array([ground[1]]))
        if depth[0] < 0:
            return None
        r = globe._radius(view, w, h)
        return float(w / 2 + r * px[0]), float(h / 2 - r * py[0])

    def _shape_arrival_view(self):
        """The view on arrival, turned as the view is now: what the grid is cut on."""
        from types import SimpleNamespace

        from mapcore.render.scene import view_for

        s = self.shape
        lat, lon, zoom_m = s.arrival
        arrival = SimpleNamespace(lat=lat, lon=lon, zoom_m=zoom_m, heading=s.heading,
                                  orientation="free" if s.heading else "north-fixed")
        return view_for(arrival, max(self.map_size[0], 1), max(self.map_size[1], 1), heading_up=True)

    def _shape_roam_grid(self, ground) -> None:
        """To the grid position this (lat, lon) is in, at the scale the view now has, so you go closer in to the edge
        you are on. The grid is cut on the view on arrival, so that is where it is looked for."""
        s = self.shape
        if ground is None or s.arrival is None:
            return
        w, h = max(self.map_size[0], 1), max(self.map_size[1], 1)
        at = self._shape_roam_screen(self._shape_arrival_view(), ground)
        if at is not None:
            n = s.grid_size
            x0, y0, x1, y1 = s.extent or (0.0, 0.0, float(w), float(h))
            s.grid_col = min(max(int(n * (at[0] - x0) / (x1 - x0)), 0), n - 1)
            s.grid_row = min(max(int(n * (at[1] - y0) / (y1 - y0)), 0), n - 1)

    def _shape_roam_mark(self) -> tuple[float, float] | None:
        """The cursor's (lat, lon), for the ring drawn there; None when not roaming."""
        return self._shape_roam_ground() if self._shape_roams() else None

    # Moving and hearing it ------------------------------------------------------------------------------------------

    def _shape_roam_not_ready(self):
        s = self.shape
        if s.working or s.shape is None:
            return self._shape_not_ready()
        if self.settings["mute"]:
            return self.Response().speak(say("shape_mode.roam.muted"), ASSERTIVE)
        return None

    def _shape_roam_every_s(self) -> float:
        """Seconds from one move to the next while a key is held."""
        return 1.0 / max(1.0, float(self.settings["shape_roam_speed"]))

    def _shape_roam_wait_s(self) -> float:
        """Seconds from the press to the first repeat (P6-T48)."""
        return max(HOLD_WAIT_S, self._shape_roam_every_s())

    def _shape_roam_key(self, name: str, way: tuple[int, int], repeat: bool):
        """A key pressed, or its next move while held, at the time hold_due() gave (P6-T47)."""
        if not self._shape_roams() or self._shape_roam_not_ready() is not None:
            self.holding = None   # what is wrong is said once, not at every repeat
        else:
            now, every = self.clock(), self._shape_roam_every_s()
            # On the beat; very late, from now, as for the movement keys.
            self._repeat_due = max(self._repeat_due + every, now + every / 2) if repeat \
                else now + self._shape_roam_wait_s()
            self.holding = name
        return self._shape_roam_move(*way, repeat=repeat)

    def _shape_roam_hold(self) -> dict:
        """hold_info() for a roaming key: no clicks, as each move brings its own sound."""
        return {"delay_ms": 1000.0 * self._shape_roam_wait_s(), "every_ms": 1000.0 * self._shape_roam_every_s(),
                "left": 1, "unlimited": True, "tick": False}

    def _shape_roam_move(self, across: int, down: int, repeat: bool = False):
        """One cell that way. At a side it says nothing: the blocked sound takes the place of the beep, or of one pulse, once
        for each press (P6-T49, P6-T50). A diagonal move slides along the side."""
        if not self._shape_roams():
            return self.Response()
        not_ready = self._shape_roam_not_ready()
        if not_ready is not None:
            return not_ready
        col, row = self._shape_roam_cell()
        to = min(max(col + across, 0), self._shape_columns() - 1), min(max(row + down, 0), self._shape_rows() - 1)
        if to == (col, row):
            return self._shape_roam_side(repeat)
        self.shape.at_side = False
        self._shape_roam_put(*to)
        return self._shape_roam_play(self.Response(redraw=True))

    def _shape_roam_side(self, repeat: bool):
        told, self.shape.at_side = repeat and self.shape.at_side, True
        bump = None
        if not told and self.earcon_on("blocked"):
            bump = self._shape_roam_placed("blocked", self._shape_roam_cell()[0])
        r = self.Response()
        if self.settings["shape_roam_sound"] == "pulse":
            self.shape.bump = bump
            return self._shape_roam_play(r)
        if bump is not None:
            self.shape.playing = None
            r.sweep = [dict(bump, at_s=0.0)]
        return r

    def _shape_roam_corner(self, top: bool):
        """Ctrl+Home and Ctrl+End: the top left cell in view, or the bottom right one, said."""
        not_ready = self._shape_roam_not_ready()
        if not_ready is not None:
            return not_ready
        self._shape_roam_put(*((0, 0) if top else (self._shape_columns() - 1, self._shape_rows() - 1)))
        return self._shape_roam_play(self.Response(redraw=True)).speak(
            say("shape_mode.roam.top_left" if top else "shape_mode.roam.bottom_right"), ASSERTIVE)

    def _shape_roam_again(self):
        """Space: the beep where the cursor is, again; with the pulsing sound, it starts or stops (P6-T53)."""
        not_ready = self._shape_roam_not_ready()
        if not_ready is not None:
            return not_ready
        if self.shape.pulsing:
            return self._shape_roam_pause("shape_mode.stopped")
        return self._shape_roam_play(self.Response())

    def _shape_roam_pause(self, words: str = "shape_mode.paused"):
        self.shape.pulsing = False
        return self.Response().speak(say(words), ASSERTIVE)

    def _shape_roam_play(self, r):
        """What the cursor's cell sounds as: a beep, in place of one still playing, or the pulse going on from here."""
        self.shape.playing = None
        r.sweep = []
        if self.settings["shape_roam_sound"] == "pulse":
            self.shape.pulsing = True   # beacon() gives it, with every response
            return r
        note = self._shape_roam_note()
        if note is not None:
            r.sweep = [dict(note, at_s=0.0)]
        return r

    def _shape_roam_note(self) -> dict | None:
        """The placed sound for the cursor's cell, from where the cell is across and the pitch of its row, as the
        scan plays it: the low tone off the land (P6-T48). None when that sound is switched off."""
        col, row = self._shape_roam_cell()
        heard = self.settings["shape_roam_heard"]
        if heard == "point" and not self.shape.line:   # a line has no land for a point to be on (P6-T96)
            share = 1.0 if self._shape_roam_on_land() else 0.0
        else:
            share = self._shape_roam_share(col, row)
        land = share > S.SPECK
        sound = S.LAND if land else S.OUTSIDE
        if not self.earcon_on(sound):
            return None
        placed = self._shape_roam_placed(sound, col)
        pitch = S.row_pitch(row + 1, self._shape_rows())
        if land and heard == "share":
            pitch *= S.pitch_of(share)
        placed["pitch"] = float(placed["pitch"] * pitch)
        return placed

    def _shape_roam_placed(self, sound: str, col: int) -> dict:
        """An earcon from where a cell this far across is, at its own volume."""
        from mapcore.sound.scene import place

        direction = -S.PAN_DEG + 2.0 * S.PAN_DEG * (col + 0.5) / self._shape_columns()
        placed = place(sound, direction % 360.0, 0.0, 0.0, 1.0, self.curve(), self.settings["sound_mode"]).to_dict()
        placed["file"] = self.earcon_file(sound)
        placed["gain"] *= placed["file"]["gain"]
        return placed

    def _shape_roam_share(self, col: int, row: int) -> float:
        """How much of a cell is land, as the scan works it out: a row of that one cell."""
        s = self.shape
        x0, y0, x1, y1 = s.frame(*self.map_size)
        wide = (x1 - x0) / self._shape_columns()
        frame = (x0 + col * wide, y0, x0 + (col + 1) * wide, y1)
        return float(S.row(s.shape, self._shape_scan_land(), s.camera(), *self.map_size, row + 1, self._shape_rows(),
                           samples=1, frame=frame).share[0])

    def _shape_roam_point(self) -> np.ndarray | None:
        """The cursor in the shape's projection, in metres; None off the globe."""
        ground = self._shape_roam_ground()
        if ground is None:
            return None
        return self.shape.shape.projection.forward(np.array([[ground[1], ground[0]]]))[0]

    def _shape_roam_on_land(self) -> bool:
        at = self._shape_roam_point()
        return at is not None and bool(shapely.contains_xy(self._shape_scan_land(), *at))

    # The pulse (P6-T46) ---------------------------------------------------------------------------------------------

    def _shape_roam_pulses(self) -> bool:
        """Whether the pulse is going, so the session's beat is its own and not the orientation beacon's."""
        return self._shape_roams() and self.shape.pulsing and self.shape.shape is not None and not self.shape.working

    def _shape_roam_pulse(self) -> dict:
        """The pulse as beacon() gives the beat: the cursor's sound, and how often, faster near an edge."""
        s = self.shape
        w = max(self.map_size[0], 1)
        x0, y0, x1, y1 = s.frame(*self.map_size)
        reach = PULSE_REACH * max(x1 - x0, y1 - y0)
        at = self._shape_roam_point()
        edges = self._shape_roam_edges()
        far = at is None or edges.is_empty
        distance = reach if far else shapely.distance(edges, shapely.Point(*at)) * w / s.across_m(w)
        return {"on": True, "placed": None if self.settings["mute"] else self._shape_roam_note(),
                "interval_s": round(pulse_s(distance, reach), 3)}

    def _shape_roam_edges(self):
        """The edges of the land in view, as lines, kept until the land or the view changes. Closer in, the land read
        ends a little beyond the view, where there is no edge, so only what is in the window counts."""
        from mapcore.render import globe

        s = self.shape
        land, view = self._shape_scan_land(), self._shape_roam_view()
        if s.edges is not None and s.edges[0] is land and s.edges[1] == view:
            return s.edges[2]
        lines = land if s.line else shapely.boundary(land)   # near a road is near the road itself (P6-T96)
        if s.level:
            w, h = self.map_size
            t = np.linspace(0.0, 1.0, 9)[:-1]
            rim = [(w * k, 0) for k in t] + [(w, h * k) for k in t] + [(w - w * k, h) for k in t] \
                + [(0, h - h * k) for k in t]
            on = [p for p in (globe.from_screen(view, w, h, x, y) for x, y in rim) if p is not None]
            if len(on) >= 3:
                window = shapely.Polygon(s.shape.projection.forward(np.array([(lon, lat) for lat, lon in on])))
                lines = shapely.intersection(lines, shapely.make_valid(window))
        s.edges = (land, view, lines)
        return lines
