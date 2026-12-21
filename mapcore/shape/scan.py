"""The scan of shape mode (P6-T27; TCH-5, TCH-1, AD-10, DP331 to DP334).

The view is cut into rows across, the scan rows. Each row is heard as a sweep from left to right: a high tone
where the row is over the area's land, a low tone where it is outside, and a click where it crosses the edge, each
panned from where it is across the view. The core works out every note, when it starts and how it is heard; the
shells' players play them as they are (AD-10), each at its start time.

The rows cover exactly what is in view, as it is drawn: each sample is the point under that spot of the window, on
the same globe the view is drawn on.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely

from mapcore.render import globe
from mapcore.render.scene import view_for

ROWS_DEFAULT = 20          # the setting "Scan rows in shape mode" at first
ROWS_MIN, ROWS_MAX = 5, 60
SAMPLES = 32               # samples across a row
ROW_S = 1.6                # one row's sweep, Up or Down
WHOLE_ROW_S = 0.5          # each row's sweep when every row is played, so 20 rows take about 12 seconds
WHOLE_GAP_S = 0.15         # the gap between rows when every row is played
PAN_DEG = 80.0             # the left and right ends of a sweep, as directions from ahead: nearly full left and right
LAND, OUTSIDE, EDGE = "scan_land", "scan_outside", "scan_edge"


@dataclass
class Row:
    """One scan row: its number from 1 at the top, and whether each sample across it is over the area's land."""
    number: int
    inside: np.ndarray       # bool, SAMPLES long, left to right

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


def land_of(shape, parts=None) -> object:
    """The area's land, in its own projection, prepared for quick point tests: the parts given (P6-T30), else all
    its parts."""
    parts = shape.parts if parts is None else parts
    # The parts never overlap, so they are put together, not joined: joining the United Kingdom's 20,000 took
    # 10 seconds (P6-T34).
    land = shapely.multipolygons([p.geom for p in parts]) if parts else shapely.Polygon()
    shapely.prepare(land)
    return land


def row(shape, land, camera, width: int, height: int, number: int, rows: int, samples: int = SAMPLES,
        frame=None) -> Row:
    """Scan row `number` (1 at the top) of `rows`, over the view the camera shows in a window width by height.
    frame, when given, is the part of the window scanned, (left, top, right, bottom) in pixels: the land's own box
    in view, so no row or sample is spent on the space round it (P6-T30). Else the whole window."""
    view = view_for(camera, width, height, heading_up=True)   # a turned view as drawn (P6-T28)
    x0, y0, x1, y1 = frame if frame is not None else (0.0, 0.0, float(width), float(height))
    sy = y0 + (number - 0.5) * (y1 - y0) / rows
    lonlat = np.full((samples, 2), np.nan)
    for c in range(samples):
        at = globe.from_screen(view, width, height, x0 + (c + 0.5) * (x1 - x0) / samples, sy)
        if at is not None:
            lonlat[c] = (at[1], at[0])
    inside = np.zeros(samples, dtype=bool)
    on = ~np.isnan(lonlat[:, 0])
    if on.any():
        xy = shape.projection.forward(lonlat[on])
        inside[on] = shapely.contains_xy(land, xy[:, 0], xy[:, 1])
    return Row(number=number, inside=inside)


def notes(row_: Row, start_s: float, sweep_s: float) -> list[tuple[str, float, float]]:
    """The notes of one row's sweep: (sound, start in seconds, direction from ahead in degrees), a tone for each
    sample, land or outside, and a click wherever the row crosses the edge, at the moment between the two."""
    n = len(row_.inside)
    step = sweep_s / n
    out = []
    for i, v in enumerate(row_.inside.tolist()):
        direction = -PAN_DEG + 2 * PAN_DEG * (i + 0.5) / n
        if i and v != bool(row_.inside[i - 1]):
            out.append((EDGE, round(start_s + i * step, 4), round(-PAN_DEG + 2 * PAN_DEG * i / n, 4)))
        out.append((LAND if v else OUTSIDE, round(start_s + i * step, 4), round(direction, 4)))
    return out


def share_words(first: int, after: int, n: int) -> tuple[int, int]:
    """A stretch as percentages across the view, from its left edge to its right edge."""
    return round(100 * first / n), round(100 * after / n)
