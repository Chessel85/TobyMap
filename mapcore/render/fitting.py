"""Where a stretch from the pack's network lies on its feature's line as drawn (P6-T85, P6-T86): a bridge
(bridges.py), or a tunnel or culvert (tunnels.py). The two lines are not quite the same, so each stretch is fitted."""
from __future__ import annotations

import numpy as np

FIT_M = 20.0        # a stretch further than this from its feature's drawn line is not on it
FIT_LENGTH = 0.35   # the stretch fitted may differ from the network's in length by this share, and FIT_M
LEAST_PX = 5.0      # a stretch shorter than this on the map is not drawn in its own way


def drawn_lines(frame: dict, wanted: set) -> dict:
    """Each wanted feature's drawn lines in screen points, joined where a pack tile's edge cut them."""
    import shapely

    xy = np.asarray(frame["line_coords"], np.float64).reshape(-1, 2)
    runs = np.asarray(frame["line_runs"]).tolist()
    parts: dict = {}
    for k, ident in enumerate(frame["line_area"]):
        if ident in wanted:
            parts.setdefault(ident, []).append(shapely.linestrings(xy[runs[k]:runs[k + 1]]))
    return {i: shapely.get_parts(shapely.line_merge(shapely.multilinestrings(v))) for i, v in parts.items()}


def located(xy: np.ndarray, lines: np.ndarray, near: float, samples: int = 5):
    """Where on a feature's drawn lines a stretch, as screen points, lies: (which line, from, to), in pixels along
    it, the last two None where the line between its two ends is the wrong one, as the road doubles back or crosses
    itself there. None where no line is within near pixels at every sample along the stretch."""
    import shapely

    stretch = shapely.linestrings(xy)
    along = shapely.line_interpolate_point(stretch, np.linspace(0.0, 1.0, samples), normalized=True)
    off = shapely.distance(lines[:, None], along[None, :]).max(axis=1)
    best = int(np.argmin(off))
    if off[best] > near:
        return None
    a, b = shapely.line_locate_point(lines[best], along[[0, -1]]).tolist()
    long = shapely.length(stretch)
    if abs(abs(b - a) - long) > FIT_LENGTH * long + near:
        return best, None, None
    return best, min(a, b), max(a, b)


def piece_of(points: np.ndarray, at: np.ndarray, low: float, high: float) -> np.ndarray:
    """The points of a line from low to high pixels along it; at is how far along each of its points is."""
    ends = np.column_stack([np.interp([low, high], at, points[:, 0]), np.interp([low, high], at, points[:, 1])])
    first, last = np.searchsorted(at, low, side="right"), np.searchsorted(at, high, side="left")
    return np.vstack([ends[:1], points[first:last], ends[1:]])


def fitted(xy: np.ndarray, lines: np.ndarray, near: float) -> np.ndarray | None:
    """The stretch of a feature's drawn lines that a bridge, as screen points, lies on; None where none is within
    near pixels all along. Where the road doubles back or crosses itself at the bridge's end, so that the stretch
    between its two ends is the wrong one, the bridge's own points are kept."""
    import shapely

    got = located(xy, lines, near)
    if got is None or got[1] is None:
        return None if got is None else xy
    points = shapely.get_coordinates(lines[got[0]])
    return piece_of(points, distances(points), got[1], got[2])


def distances(points: np.ndarray) -> np.ndarray:
    """How far along a line each of its points is."""
    return np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(points, axis=0).T))])
