"""Cutting shapes to a rectangle that never fails on a damaged shape (P5-T2t).

GEOS's clip_by_rect throws on some shapes whose outline crosses itself, depending on where the rectangle falls: a
park near Swaythling in the Hampshire pack lost whole drawings on a walk in network mode. One such shape in a chunk
of thousands throws for them all, so the chunk is cut again shape by shape, and a shape that still throws is
repaired with make_valid and cut again; one that cannot be cut is left out (empty)."""
from __future__ import annotations

import numpy as np
import shapely


def clip_by_rect(geoms, xmin: float, ymin: float, xmax: float, ymax: float):
    """shapely.clip_by_rect for an array of shapes (or one shape), never throwing on a damaged shape."""
    try:
        return shapely.clip_by_rect(geoms, xmin, ymin, xmax, ymax)
    except shapely.errors.GEOSException:
        pass
    if not isinstance(geoms, np.ndarray):
        return _one(geoms, xmin, ymin, xmax, ymax)
    out = np.empty(len(geoms), object)
    for i, g in enumerate(geoms):
        out[i] = _one(g, xmin, ymin, xmax, ymax)
    return out


def _one(g, xmin, ymin, xmax, ymax):
    try:
        return shapely.clip_by_rect(g, xmin, ymin, xmax, ymax)
    except shapely.errors.GEOSException:
        pass
    try:
        return shapely.clip_by_rect(shapely.make_valid(g), xmin, ymin, xmax, ymax)
    except shapely.errors.GEOSException:
        return shapely.Polygon()
