"""Bridges on the drawn map (P6-T85; VIS-1, AD-6).

Every line is drawn first, then each bridge again on top of it, one at a time: a plain deck that breaks whatever
goes under, an edge along each side with a short tick turned outwards at each corner, then the road itself again
along the deck. No order of layers or features could do it, as a road can cross over itself.

Where the bridges are comes from the pack's network (Networks.sections): the stretch of a link that is on a bridge.
The network's line is not quite the drawn one: its junctions are tidied, and a slip road can bear its motorway's
identifier though the map does not draw it. So each bridge is fitted onto its feature's line as drawn, and left out
where that line is not there; a layer switched off has no bridges.

The bridges are more runs of the frame's lines, with styles of their own, so the shells paint them with no code for
bridges. A line's "cap" of "flat" ends it exactly at its last point, so a deck covers no more than its bridge.

Tunnels and culverts (P6-T86) come from the same place and are fitted the same way, then cut out of their lines by
mapcore/render/tunnels.py, before the bridges are drawn.
"""
from __future__ import annotations

import numpy as np

from mapcore.geo import geodesy
from mapcore.render import globe, tunnels
from mapcore.render.fitting import FIT_M, LEAST_PX, drawn_lines, fitted

BRIDGES_BELOW_KM = 2.5   # the widest zoom that draws bridges: wider, they are specks
EDGE_PX = 3.5            # from the middle of the road to each edge of its bridge
TICK_PX = 3.5            # how far each corner's tick goes, both outwards and beyond the bridge's end
SAME_PX = 0.7            # points closer than this are one


def _runs_of(xy: np.ndarray) -> np.ndarray:
    """The points without those closer than SAME_PX to the last one kept; the two ends are always kept."""
    kept = [0]
    for i in range(1, len(xy) - 1):
        if np.hypot(*(xy[i] - xy[kept[-1]])) >= SAME_PX and np.hypot(*(xy[i] - xy[-1])) >= SAME_PX:
            kept.append(i)
    return xy[kept + [len(xy) - 1]]


def edges(xy: np.ndarray, half: float = EDGE_PX, tick: float = TICK_PX) -> tuple[np.ndarray, np.ndarray]:
    """The two edges of a bridge along screen points: each a line half pixels to one side, with a tick at each end
    turned outwards and beyond the end."""
    step = np.diff(xy, axis=0)
    way = step / np.hypot(step[:, 0], step[:, 1])[:, None]
    before, after = np.vstack([way[:1], way]), np.vstack([way, way[-1:]])
    mean = before + after
    size = np.hypot(mean[:, 0], mean[:, 1])
    sharp = size < 0.5   # the road all but doubles back: the edge follows the stretch after
    mean = np.where(sharp[:, None], after, mean / np.where(sharp, 1.0, size)[:, None])
    # Further out at a bend, so each stretch of the edge stays half from its road, but never more than twice.
    out = half / np.maximum(np.abs((mean * after).sum(axis=1)), 0.5)
    side = np.column_stack([-mean[:, 1], mean[:, 0]])
    made = []
    for sign in (1.0, -1.0):
        line = xy + side * (sign * out)[:, None]
        first = line[0] + (side[0] * sign - way[0]) * tick
        last = line[-1] + (side[-1] * sign + way[-1]) * tick
        made.append(np.vstack([first, line, last]))
    return made[0], made[1]


def bridge_steps(store, packs, frame: dict, view, cx: float, cy: float, r: float, width: int, height: int,
                 intervals, south: float, north: float, theme: dict):
    """A generator, a step for each network record read (P3-T24a), that returns the frame's line entries with the
    bridges in view added, and the tunnels and culverts dashed or cut out, or {} where there are none."""
    nets = getattr(store, "network", None)
    style_of = dict(zip(frame["line_area"], np.asarray(frame["line_style"]).tolist()))   # the features drawn
    if nets is None or not style_of:
        return {}
    styles = list(frame["line_styles"])
    deck = len(styles)
    styles += [{"stroke": theme["bridge_deck"], "width": 2 * EDGE_PX, "cap": "flat"},
               {"stroke": theme["line"], "width": theme["line_width"], "cap": "flat"}]
    found_all, buried, done = [], [], set()
    for p in packs:
        for found in nets.sections(p, intervals, south, north):
            for key, category, feature, shape in found:
                if key in done or feature not in style_of:
                    continue
                done.add(key)
                if category != "bridge":
                    buried += [(category, feature, xy) for xy in tunnels.in_view(
                        shape, view, cx, cy, r, width, height, intervals, south, north)]
                    continue
                px, py, depth = globe.project_points(view, shape[:, 0], shape[:, 1])
                if (depth < 0).any():
                    continue
                xy = np.column_stack([cx + r * px, cy - r * py])
                low, high = xy.min(axis=0), xy.max(axis=0)
                if high[0] < 0 or high[1] < 0 or low[0] > width or low[1] > height:
                    continue
                if len(xy) >= 2:
                    found_all.append((feature, xy))
            yield
    lines = drawn_lines(frame, {feature for feature, _xy in found_all} | {b[1] for b in buried})
    near = FIT_M * r / geodesy.R_MEAN_M
    cut = {}
    if buried:
        yield
        cut = yield from tunnels.cut_steps(frame, styles, lines, buried, near, r / geodesy.R_MEAN_M,
                                           deck + 1)
        frame = {**frame, **cut}
        yield
    coords, counts, style, area = [], [], [], []
    for feature, xy in found_all:
        xy = fitted(xy, lines[feature], near)
        if xy is None or np.hypot(*np.diff(xy, axis=0).T).sum() < LEAST_PX:
            continue
        xy = _runs_of(xy)
        if (np.hypot(*np.diff(xy, axis=0).T) == 0).any():
            continue
        left, right = edges(xy)
        for line, kind in ((xy, deck), (left, deck + 1), (right, deck + 1), (xy, style_of[feature])):
            coords.append(line)
            counts.append(len(line))
            style.append(kind)
            area.append(feature)
    if not coords:
        return cut
    runs = np.asarray(frame["line_runs"])
    return {**cut, "line_coords": np.concatenate([frame["line_coords"], np.concatenate(coords).ravel()]).astype(np.float32),
            "line_runs": np.concatenate([runs, runs[-1] + np.cumsum(counts)]).astype(np.int32),
            "line_style": np.concatenate([frame["line_style"], style]).astype(np.int32),
            "line_area": list(frame["line_area"]) + area, "line_styles": styles}
