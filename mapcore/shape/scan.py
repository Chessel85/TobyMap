"""The scan of shape mode (P6-T27; TCH-5, TCH-1, AD-10, DP331 to DP334).

The view is cut into rows across, the scan rows. Each row is heard as a sweep from left to right: a high tone
where the row is over the area's land, a low tone where it is outside, and a click where it crosses the edge, each
panned from where it is across the view. The core works out every note, when it starts and how it is heard; the
shells' players play them as they are (AD-10), each at its start time.

The rows cover exactly what is in view, as it is drawn, on the same globe the view is drawn on. Each sample is a
cell of the row, its share of the row's width and the row's height, and is heard as land when any land is in it,
the land tone higher the more of the cell is land, an octave from a speck to all land (P6-T35). Small islands are
heard so, which a point at each cell's middle missed, as Shetland in the United Kingdom's top rows.

A line, such as a motorway, has no land (P6-T96): a cell it goes through is all high, any other low, with nothing
between and no clicks, as it has no edge to cross.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely

from mapcore.render import globe
from mapcore.render.scene import view_for

# Rows and samples are multiples of 3, as each step closer in divides the view into thirds: a cell is then exactly
# 3 by 3 cells of the next scale (P6-T46).
ROWS_DEFAULT = 21          # the setting "Scan rows in shape mode" at first
ROWS_MIN, ROWS_MAX = 6, 60
SAMPLES = 33               # samples across a row, the setting "Columns" at first
COLUMNS_MIN, COLUMNS_MAX = 6, 60
ROW_S = 1.6                # one row's sweep, Up or Down
WHOLE_ROW_S = 0.5          # each row's sweep when every row is played, so 21 rows take about 13 seconds
WHOLE_GAP_S = 0.15         # the gap between rows when every row is played
PAN_DEG = 80.0             # the left and right ends of a sweep, as directions from ahead: nearly full left and right
LAND, OUTSIDE, EDGE = "scan_land", "scan_outside", "scan_edge"
RECT_SHARE = 0.95          # a cell this much of its own box is measured by its box
SPECK = 1e-6               # a cell with less than this share of land counts as none
_trees: dict = {}          # the last land's parts in an STRtree, by the land's id, kept while the land is


def _tree(land):
    """The land's parts and an STRtree of them, made once for each land."""
    got = _trees.get(id(land))
    if got is None or got[0] is not land:
        parts = np.array(shapely.get_parts(land), dtype=object)
        got = (land, parts, shapely.STRtree(parts))
        _trees.clear()
        _trees[id(land)] = got
    return got[1], got[2]


@dataclass
class Row:
    """One scan row: its number from 1 at the top, whether each cell across it holds any of the area's land, and
    how much of the cell is land, from 0 to 1."""
    number: int
    inside: np.ndarray       # bool, SAMPLES long, left to right
    share: np.ndarray | None = None   # float, the share of each cell that is land; None as inside, 0 or 1

    @property
    def runs(self) -> list[tuple[int, int]]:
        """The stretches of land, as (first sample, sample after the last), left to right."""
        out, start = [], None
        for i, v in enumerate(self.inside.tolist() + [False]):
            if v and start is None:
                start = i
            elif not v and start is not None:
                out.append((start, i))
                start = None
        return out


def join(shapes) -> object:
    """Shapes joined to one, their polygons only. An outline valid in longitude and latitude can cross itself once
    projected, as one in Canada does, and cannot be joined as it is: each is mended first then (P6-T46)."""
    try:
        return shapely.union_all(shapes)
    except shapely.errors.GEOSException:
        parts = shapely.get_parts(shapely.get_parts(shapely.make_valid(np.array(shapes, dtype=object))))
        return shapely.union_all([p for p in parts if p.geom_type == "Polygon"])


def land_of(shape, parts=None) -> object:
    """The area's land, in its own projection, prepared for quick point tests: the parts given (P6-T30), else all
    its parts."""
    parts = shape.parts if parts is None else parts
    if shape.line is not None and parts:
        return parts[0].geom
    # The parts never overlap, so they are put together, not joined: joining the United Kingdom's 20,000 took
    # 10 seconds (P6-T34).
    land = shapely.multipolygons([p.geom for p in parts]) if parts else shapely.Polygon()
    shapely.prepare(land)
    return land


def row(shape, land, camera, width: int, height: int, number: int, rows: int, samples: int = SAMPLES,
        frame=None) -> Row:
    """Scan row `number` (1 at the top) of `rows`, over the view the camera shows in a window width by height.
    frame, when given, is the part of the window scanned, (left, top, right, bottom) in pixels: ShapeMode.frame,
    so no row or sample is spent on the space round the land (P6-T30). Else the whole window."""
    view = view_for(camera, width, height, heading_up=True)   # a turned view as drawn (P6-T28)
    x0, y0, x1, y1 = frame if frame is not None else (0.0, 0.0, float(width), float(height))
    top, bottom = y0 + (number - 1) * (y1 - y0) / rows, y0 + number * (y1 - y0) / rows
    # The cells' corners, along the row's top and bottom, on the globe and then in the area's projection.
    corners = np.full((2, samples + 1, 2), np.nan)
    for j, sy in enumerate((top, bottom)):
        for c in range(samples + 1):
            at = globe.from_screen(view, width, height, x0 + c * (x1 - x0) / samples, sy)
            if at is not None:
                corners[j, c] = (at[1], at[0])
    share = np.zeros(samples)
    whole = ~np.isnan(corners[..., 0]).any(axis=0)
    cells = [None] * samples
    flat = corners.reshape(-1, 2)
    on = ~np.isnan(flat[:, 0])
    xy = np.full_like(flat, np.nan)
    if on.any():
        xy[on] = shape.projection.forward(flat[on])
    xy = xy.reshape(2, samples + 1, 2)
    for c in range(samples):
        if whole[c] and whole[c + 1]:
            cells[c] = shapely.Polygon([xy[0, c], xy[0, c + 1], xy[1, c + 1], xy[1, c]])
    made = [c for c in range(samples) if cells[c] is not None and cells[c].area > 0]
    if made and not land.is_empty:
        boxes = np.array([cells[c] for c in made], dtype=object)
        parts, tree = _tree(land)
        if shape.line is not None:
            share[np.array(made)[np.unique(tree.query(boxes, predicate="intersects")[0])]] = 1.0
            return Row(number=number, inside=share > SPECK, share=share)
        # The land near the row first, cut to the row's box: cutting a cell from all of Great Britain's outline,
        # 32 times a row, took 3 seconds for 20 rows.
        bounds = shapely.total_bounds(boxes)
        near = parts[tree.query(shapely.box(*bounds), predicate="intersects")]
        near = shapely.clip_by_rect(near, *bounds) if len(near) else near
        near = np.array([g for g in near if not g.is_empty], dtype=object)
        pairs = shapely.STRtree(near).query(boxes, predicate="intersects") if len(near) else np.zeros((2, 0), int)
        if pairs.shape[1]:
            # Each piece cut to the cell's box, which is quick, then to the cell itself, which is small now.
            cut = np.array([shapely.clip_by_rect(near[j], *boxes[i].bounds) for i, j in zip(pairs[0], pairs[1])],
                           dtype=object)
            got = shapely.area(cut)
            # A cell that is not its own box, as in a turned view, is cut exactly; a cell that nearly is, as with
            # north at the top, is measured by its box, as cutting exactly took most of a full scan's time.
            squarish = shapely.area(boxes) >= RECT_SHARE * shapely.area(shapely.envelope(boxes))
            skew = ~squarish[pairs[0]]
            if skew.any():
                got[skew] = shapely.area(shapely.intersection(boxes[pairs[0][skew]], cut[skew]))
            land_area = np.zeros(len(made))
            np.add.at(land_area, pairs[0], got)
            share[made] = np.clip(land_area / shapely.area(boxes), 0.0, 1.0)
    # A cell off the edge of the globe, as at a hemisphere's rim: its middle point, as before.
    for c in range(samples):
        if cells[c] is None:
            at = globe.from_screen(view, width, height, x0 + (c + 0.5) * (x1 - x0) / samples, (top + bottom) / 2)
            if at is not None:
                px, py = shape.projection.forward(np.array([[at[1], at[0]]]))[0]
                share[c] = float(shapely.contains_xy(land, px, py))
    return Row(number=number, inside=share > SPECK, share=share)


def pitch_of(share: float) -> float:
    """The land tone's pitch for a cell this share land: an octave from a speck, half the pitch, to all land."""
    return float(2.0 ** (min(max(share, 0.0), 1.0) - 1.0))


# The rows' tones fall a little from the top row to the bottom, half an octave in all (P6-T36), as the panel's tones
# are higher towards the north. Only the clicks at the edges keep one pitch.
ROW_SPAN_OCTAVES = 0.5


def row_pitch(number: int, rows: int) -> float:
    """The pitch of a row's tones: a quarter of an octave up at the top row, a quarter down at the bottom."""
    if rows <= 1:
        return 1.0
    return float(2.0 ** (ROW_SPAN_OCTAVES * (0.5 - (number - 1) / (rows - 1))))


def notes(row_: Row, start_s: float, sweep_s: float, rows: int = 0) -> list[tuple]:
    """The notes of one row's sweep: (sound, start in seconds, direction from ahead in degrees, pitch), a tone for
    each cell, land or outside, and a click wherever the row crosses the edge, at the moment between the two. A
    land tone's pitch says how much of its cell is land (P6-T35), and every tone is a little lower the further down
    the row is, out of rows (P6-T36)."""
    n = len(row_.inside)
    down = row_pitch(row_.number, rows)
    step = sweep_s / n
    out = []
    share = row_.share if row_.share is not None else row_.inside.astype(float)
    for i, v in enumerate(row_.inside.tolist()):
        direction = -PAN_DEG + 2 * PAN_DEG * (i + 0.5) / n
        if i and v != bool(row_.inside[i - 1]):
            out.append((EDGE, round(start_s + i * step, 4), round(-PAN_DEG + 2 * PAN_DEG * i / n, 4), 1.0))
        out.append((LAND if v else OUTSIDE, round(start_s + i * step, 4), round(direction, 4),
                    (pitch_of(float(share[i])) if v else 1.0) * down))
    return out


def sweep_s(seconds: float, columns: int) -> float:
    """A row's sweep, given its time at 33 columns: longer for more, so each sound lasts as long; never shorter."""
    return seconds * max(1.0, columns / SAMPLES)


def share_words(first: int, after: int, n: int) -> tuple[int, int]:
    """A stretch as percentages across the view, from its left edge to its right edge."""
    return round(100 * first / n), round(100 * after / n)
