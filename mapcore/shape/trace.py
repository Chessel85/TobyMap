"""Tracing the edge in shape mode (P6-T51; TCH-5, TCH-1, AD-10): once round one part from 12 o'clock, clockwise, heard
as the raster scan and Roaming are: from the left or right for where the edge is across, and higher for further up.

It goes round as the drive does (mapcore/shape/drive.py), on the same clock and the same edge, with nobody steering and
no way travelled said. A turned view is traced as it is drawn.

With all of the part in view, its whole edge is traced. Closer in, only the edge in the grid cell in view is (P6-T54), at
a detail to suit the scale, and the cell's sides are the full left and right, and its top and bottom the highest and
lowest pitch, as in the scan. The edge may come and go: each stretch of it is traced in its turn, clockwise round the
part, with a short silence before the next. Going to another grid cell stops the tracing; but closer in while it is
paused goes to where it had reached, and it stays paused there (P6-T55).

The tone goes at one speed as heard, whatever the scale: how far it has gone is reckoned across and up what the sound
covers, each 1 from end to end, and the setting is the time a circle filling that would take (P6-T55).

The sound is one tone that goes on and glides. Ctrl+Space pauses it and Space goes on; Space while it goes stops it, back
at its start (P6-T52). ShapeCommands takes these in as a mixin.
"""
from __future__ import annotations

import numpy as np
import shapely

from mapcore.describe import say
from mapcore.describe import words
from mapcore.shape import drive as D
from mapcore.shape import measures as M
from mapcore.shape import scan as S
from mapcore.shape.mode import READ_SHARE, long_estimate_m

TONE = "trace_edge"       # the earcon of the tone that goes on
TONE_S = 0.1              # from one move of the tone to the next; it glides between them
# Height is all in the pitch here, with no row to count, so it has three times the scan's half octave. The top is as
# the scan's top row.
SPAN_OCTAVES = 1.5
TOP_PITCH = 2.0 ** (S.ROW_SPAN_OCTAVES / 2.0)
CIRCLE = float(np.pi)      # once round a circle filling the view, in views: how far a trace goes in the time set
LEAST_PIXELS = 3.0        # a stretch of edge shorter than this on the screen is not traced


def pitch_at(up: float) -> float:
    """The pitch this far up the shape, from 0 at its bottom to 1 at its top."""
    return float(TOP_PITCH * 2.0 ** (SPAN_OCTAVES * (min(max(up, 0.0), 1.0) - 1.0)))


def stretches(xy: np.ndarray, px: np.ndarray, py: np.ndarray, seen: np.ndarray, frame) -> list[tuple]:
    """The stretches of a closed ring inside a frame, (left, top, right, bottom) in pixels, in the ring's own order:
    each as its points, their pixels across and their pixels down, cut where the ring crosses the frame. px and py are
    where the ring's points fall on the screen, and seen says which are on the near side of the globe."""
    x0, y0, x1, y1 = frame
    ring = np.column_stack([xy, px, py])[:-1]
    inside = (seen[:-1] & (px[:-1] >= x0) & (px[:-1] <= x1) & (py[:-1] >= y0) & (py[:-1] <= y1))
    # From a point outside the frame, so no stretch runs over the join; a ring wholly inside, from its top.
    first = int(np.argmin(inside)) if not inside.all() else int(np.argmin(ring[:, 3]))
    ring, seen = np.roll(ring, -first, axis=0), np.roll(seen[:-1], -first)
    ring, seen = np.vstack([ring, ring[:1]]), np.append(seen, seen[0])
    a, step = ring[:-1], np.diff(ring, axis=0)
    enter, leave = np.zeros(len(a)), np.ones(len(a))
    keep = seen[:-1] & seen[1:]
    for p, q in ((-step[:, 2], a[:, 2] - x0), (step[:, 2], x1 - a[:, 2]),
                 (-step[:, 3], a[:, 3] - y0), (step[:, 3], y1 - a[:, 3])):
        t = np.divide(q, p, out=np.zeros(len(a)), where=p != 0)
        enter = np.where(p < 0, np.maximum(enter, t), enter)
        leave = np.where(p > 0, np.minimum(leave, t), leave)
        keep &= (p != 0) | (q >= 0)
    keep &= enter < leave
    out, points = [], []
    for i in np.flatnonzero(keep).tolist():
        if points and not (i == last + 1 and leave[last] == 1.0 and enter[i] == 0.0):
            out.append(np.array(points))
            points = []
        if not points:
            points.append(a[i] + enter[i] * step[i])
        points.append(a[i] + leave[i] * step[i])
        last = i
    if points:
        out.append(np.array(points))
    return [(p[:, :2], p[:, 2], p[:, 3]) for p in out]


class TraceCommands:
    """The tracing part of ShapeCommands."""

    # The edge in one grid cell (P6-T54) ------------------------------------------------------------------------------

    def _shape_trace_view(self) -> tuple | None:
        """The grid cell a trace is of, and the way the view is turned; None with all of the part in view."""
        s = self.shape
        return (s.level, s.grid_col, s.grid_row, s.heading) if s.level else None

    def _shape_trace_check(self) -> None:
        """After every command: a trace of what is no longer in view is over, and Space starts one of what now is."""
        s = self.shape
        if s is not None and s.drive is not None and self._shape_traces() and s.drive.view != self._shape_trace_view():
            s.drive = None

    def _shape_trace_rings(self, part, pixel: float, coarse: float, tolerance: float) -> list[tuple]:
        """The part's outer edge as closed rings, clockwise, at a tolerance, each with whether it is surely the part's
        and not an island too small to be a part. Where a pixel is finer than the outline the measures read, it is the
        outline in view, read as finely, which can be in several polygons there."""
        if pixel >= coarse:
            return [(D.ring_of(part.geom, tolerance), True)]
        s = self.shape
        geoms, _tolerance = self.store.outline(s.area, pixel, within=self._shape_view_box())
        flat = [M._project(g, s.shape.projection) for g in geoms if g is not None and not g.is_empty]
        # Only what meets the view is joined: the pack tiles read reach beyond it, and can hold hundreds of islands.
        pieces = shapely.get_parts(np.array(flat, dtype=object))
        pieces = pieces[shapely.intersects(pieces, self._shape_trace_window())]
        polygons = [p for p in M._join(pieces) if p.geom_type == "Polygon" and p.area > 0]
        if not polygons:
            return []
        # Whose each is goes by a point well inside it: the part it is in, else the nearest one.
        geoms = np.array([q.geom for q in s.shape.parts], dtype=object)
        inside = shapely.point_on_surface(np.array(polygons, dtype=object))
        nearest, distance = shapely.STRtree(geoms).query_nearest(inside, all_matches=False, return_distance=True)
        return [(D.ring_of(polygons[i], tolerance), away == 0.0)
                for i, k, away in zip(nearest[0].tolist(), nearest[1].tolist(), distance.tolist())
                if s.shape.parts[k] is part]

    def _shape_trace_window(self):
        """A box round the view, in the shape's projection."""
        from mapcore.render import globe

        w, h = max(self.map_size[0], 1), max(self.map_size[1], 1)
        view = self._shape_roam_view()
        on = [globe.from_screen(view, w, h, w * i / 8, h * j / 8) for i in range(9) for j in range(9)]
        xy = self.shape.shape.projection.forward(np.array([(at[1], at[0]) for at in on if at is not None]))
        (x0, y0), (x1, y1) = xy.min(axis=0), xy.max(axis=0)
        spare = 0.05 * max(x1 - x0, y1 - y0)
        return shapely.box(x0 - spare, y0 - spare, x1 + spare, y1 + spare)

    def _shape_trace_make(self, part) -> D.Drive | None:
        """The trace of the part's edge in the grid cell in view; None when none of it is there."""
        from mapcore.render import globe

        s = self.shape
        w, h = max(self.map_size[0], 1), max(self.map_size[1], 1)
        pixel, coarse = s.across_m(w) / w, READ_SHARE * long_estimate_m(s.area.record["bbox"])
        tolerance = D.DETAIL_PIXELS * pixel
        view, frame = self._shape_roam_view(), s.frame(w, h)
        r = globe._radius(view, w, h)
        whole = shapely.LineString(D.make(s.shape, part, max(tolerance, coarse)).xy)   # clockwise from 12 o'clock
        found = []
        for ring, sure in self._shape_trace_rings(part, pixel, coarse, tolerance):
            line = shapely.LineString(ring)
            xy = shapely.get_coordinates(shapely.segmentize(line, max(20.0 * pixel, line.length / 20_000.0)))
            lat, lon = s.shape.projection.inverse_many(xy)
            px, py, depth = globe.project_points(view, lat, lon)
            px, py = w / 2 + r * px, h / 2 - r * py
            if not sure and ((px >= 0) & (px <= w) & (py >= 0) & (py <= h)).all():
                continue   # an island, all in view; what goes on beyond the view can be this part's rim, drawn finer
            for points, x, y in stretches(xy, px, py, depth >= 0, frame):
                if np.hypot(np.diff(x), np.diff(y)).sum() >= LEAST_PIXELS:
                    found.append((whole.project(shapely.Point(points[0])), points, x, y))
        if not found:
            return None
        found.sort(key=lambda f: f[0])
        along, starts, gone = [], [], 0.0
        x0, y0, x1, y1 = frame
        for _at, _points, x, y in found:
            far = gone + np.append(0.0, np.cumsum(np.hypot(np.diff(x) / (x1 - x0), np.diff(y) / (y1 - y0))))
            along.append(far)
            starts.append(gone)
            gone = float(far[-1])
        middle = part.geom.centroid
        drive = D.Drive(xy=np.vstack([f[1] for f in found]), along=np.concatenate(along),
                        projection=s.shape.projection, reach_m=M.BORDER_REACH * max(tolerance, coarse),
                        six_m=gone / 2.0, middle=s.shape.projection.inverse(middle.x, middle.y))
        drive.view, drive.starts = self._shape_trace_view(), np.array(starts)
        drive.screen = (drive.view, (np.concatenate([f[2] for f in found]) - x0) / (x1 - x0),
                        (y1 - np.concatenate([f[3] for f in found])) / (y1 - y0))
        return drive

    def _shape_trace_paused(self) -> tuple[float, float] | None:
        """Where a paused trace had reached, as (lat, lon); None when none is paused."""
        drive = self.shape.drive
        if drive is None or not self._shape_traces() or drive.running or not drive.beat:
            return None
        return drive.projection.inverse(*drive.xy_at(drive.at_m))

    def _shape_trace_into(self, ground):
        """After a step closer in from a paused trace (P6-T55): to the grid cell of the place it had reached, where the
        trace is paused still, at the nearest place on the edge there, for Space to go on from. Answers that place."""
        s = self.shape
        self._shape_roam_grid(ground)
        s.place(*self.map_size)
        [part] = self._shape_chosen()
        drive = s.drive = self._shape_trace_make(part)
        if drive is None:
            return ground
        at = drive.projection.forward(np.array([[ground[1], ground[0]]]))[0]
        k = int(np.argmin(np.hypot(*(drive.xy - at).T)))
        if k + 1 < len(drive.along) and drive.along[k + 1] == drive.along[k]:
            k -= 1   # the last point of a stretch is as far on as the first of the next
        drive.at_m, drive.beat = float(drive.along[k]), 1
        return drive.projection.inverse(*drive.xy[k])

    # The trace -------------------------------------------------------------------------------------------------------

    def _shape_traces(self) -> bool:
        return self.settings["shape_listen"] == "trace"

    def _shape_trace_at(self, drive) -> tuple[float, float]:
        """Where the drive is on the screen, as shares of the part's own box there, or of the grid cell when only the
        edge in one is traced: (across from its left, up from its bottom), each 0 to 1."""
        self._shape_trace_reckon(drive)
        _key, across, up = drive.screen
        return float(np.interp(drive.at_m, drive.along, across)), float(np.interp(drive.at_m, drive.along, up))

    def _shape_trace_reckon(self, drive) -> None:
        """Where the edge's points are on the screen, and how far round each is there, worked out afresh when the view of
        the whole edge has changed, as when it is turned; the trace stays at its place on the edge."""
        s = self.shape
        key = drive.view or (s.arrival, s.heading, tuple(self.map_size))
        if drive.screen is not None and drive.screen[0] == key:
            return
        across, up = self._shape_trace_screen(drive)
        drive.screen = (key, across, up)
        along = np.append(0.0, np.cumsum(np.hypot(np.diff(across), np.diff(up))))
        drive.at_m, drive.six_m, drive.began_m = np.interp([drive.at_m, drive.six_m, drive.began_m],
                                                           drive.along, along).tolist()
        drive.along = along

    def _shape_trace_screen(self, drive) -> tuple[np.ndarray, np.ndarray]:
        from mapcore.render import globe

        lat, lon = drive.projection.inverse_many(drive.xy)
        px, py, _depth = globe.project_points(self._shape_arrival_view(), lat, lon)

        def share(v):
            low, wide = float(v.min()), float(v.max() - v.min())
            return (v - low) / wide if wide > 0 else np.full(len(v), 0.5)

        return share(np.asarray(px, dtype=float)), share(np.asarray(py, dtype=float))

    def _shape_trace_step(self, r):
        """One move: on by the time gone since the last, so a late move does not make the lap longer; the sound
        there; and the neighbour named where the edge changes."""
        drive, now = self.shape.drive, self.clock()
        drive.due = max(drive.due + TONE_S, now + TONE_S / 2)
        placed = None
        if drive.view is not None and drive.stretch is None:
            drive.stretch = int(np.searchsorted(drive.starts, drive.at_m, side="right")) - 1
        if drive.hush:   # at the start of the next stretch of edge, still silent, so the tone is not heard to go there
            drive.hush -= 1
            placed = self._shape_trace_tone(drive, silent=True)
        elif drive.then is not None:
            before = self._shape_trace_tone(drive, silent=True) if drive.view is not None else None
            drive.at_m = min(drive.at_m + self._shape_drive_speed(drive.length_m) * max(0.0, now - drive.then),
                             drive.length_m)
            if drive.view is not None and self._shape_trace_next(drive):
                placed = before
        drive.then = now
        drive.beat += 1
        if not self.settings["mute"]:
            r.tones = {"glide_s": TONE_S, "placed": self._shape_trace_tone(drive) if placed is None else placed}
        self._shape_edge_look()
        del drive.to_say[:-1]   # one passed before it could be said is left out, not said late
        self._shape_drive_say(r, now)
        return r

    @staticmethod
    def _shape_trace_next(drive) -> bool:
        """Whether the last move went on past a stretch of the edge in view: the trace is then put at the start of the
        next, however short that is."""
        after = drive.stretch + 1
        if after >= len(drive.starts) or drive.at_m < drive.starts[after]:
            return False
        drive.stretch, drive.at_m, drive.hush = after, float(drive.starts[after]), 1
        return True

    def _shape_trace_tone(self, drive, silent: bool = False) -> list[dict]:
        """The tone where the drive is; none when its earcon is switched off."""
        from mapcore.sound.scene import place_tone

        if not self.earcon_on(TONE):
            return []
        across, up = self._shape_trace_at(drive)
        mode, file = self.settings["sound_mode"], self.earcon_file(TONE)
        # A tone's pitch and brightness fall to the side; here the pitch is the height alone.
        ahead = place_tone(TONE, 0.0, 0.0, mode)
        placed = place_tone(TONE, (-S.PAN_DEG + 2.0 * S.PAN_DEG * across) % 360.0, 0.0, mode).to_dict()
        placed.update(file=file, gain=0.0 if silent else ahead.gain * file["gain"],
                      cutoff_hz=ahead.cutoff_hz, pitch=pitch_at(up))
        return [placed]

    @staticmethod
    def _shape_trace_edge_words(edge: str) -> str:
        """ "Sudan." or "Coast.": the name alone, as a lap is short."""
        if not edge:
            return say("shape_mode.drive.coast")
        return words.sentence_start(say("shape_mode.drive.trace_border", name=words.name_after_of(edge)))
