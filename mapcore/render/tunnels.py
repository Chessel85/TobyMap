"""Tunnels and culverts on the drawn map (P6-T86; VIS-1, AD-6, DP340).

A bridge is drawn over what is there (bridges.py); a tunnel must first be taken out of its line. Each feature with a
tunnel or culvert in view has its lines drawn again without those stretches, in the same place in the drawing order:

* a tunnel, or a culvert longer than CULVERT_SHORT_M, is dashes, with a bracket at each mouth;
* a shorter culvert is a gap.

So whatever goes over is unbroken. The dashes are short runs of the frame's lines, worked out here, so the shells need
no dashed line style and both draw the same dashes.

The network ends a tunnel at each junction, as where two railway lines part underground. Stretches that meet on one
line are joined, and an end where another tunnel carries on is not a mouth.
"""
from __future__ import annotations

import numpy as np

from mapcore.render import fitting, globe

CULVERT_SHORT_M = 50.0   # a culvert no longer than this is a gap, a longer one dashes
DASH_PX = 10.0           # from the start of one dash to the next, about: a whole number fills the tunnel
DASH_SHARE = 0.6         # the dash's share of that, its gaps at each end
MOUTH_PX = 3.5           # from the middle of the line to each side of the bracket at a mouth
ARM_PX = 3.5             # how far the bracket's arms go along the open line
SAMPLE_PX = 20.0         # a tunnel is compared with its drawn line about this often
SAMPLES_MOST = 40
TOUCH_M = 3.0            # stretches closer than this, or a pixel, meet: a junction is tidied a little
PER_STEP = 50             # tunnels, or features, worked on in one step of a drawing (P3-T24a)
SLIVER_PX = 0.5          # less open line than this, left at a stretch's end, is not drawn
BEYOND_M, BEYOND_PX = 10.0, 4.0   # how far beyond an end another tunnel is looked for, the larger


def in_view(shape: np.ndarray, view, cx: float, cy: float, r: float, width: int, height: int, intervals,
            south: float, north: float) -> list[np.ndarray]:
    """The parts of a tunnel, given as (latitude, longitude) points, in the area the frame's lines are cut to, as
    screen points: none where no part is on the map. A tunnel can be longer than the map is wide, and its line as
    drawn stops where the frame was cut."""
    import shapely

    if len(shape) < 2:
        return []
    shape = np.asarray(shape, np.float64)
    (s, w), (n, e) = shape.min(axis=0), shape.max(axis=0)
    made = []
    for west, east in intervals:
        if e < west or w > east or n < south or s > north:
            continue
        if w >= west and e <= east and s >= south and n <= north:   # nearly every one: nothing to cut
            parts = [shape[:, ::-1]]
        else:
            line = shapely.linestrings(shape[:, ::-1])
            parts = [shapely.get_coordinates(g) for g in shapely.get_parts(
                shapely.clip_by_rect(line, west, south, east, north))]
        for lonlat in parts:
            if len(lonlat) < 2:
                continue
            px, py, depth = globe.project_points(view, lonlat[:, 1], lonlat[:, 0])
            xy = np.column_stack([cx + r * px, cy - r * py])
            low, high = xy.min(axis=0), xy.max(axis=0)
            if (depth >= 0).all() and high[0] >= 0 and high[1] >= 0 and low[0] <= width and low[1] <= height:
                made.append(xy)
    return made


def joined(stretches: list, near: float) -> list:
    """(from, to) stretches of one line in order, those that overlap or are within near joined."""
    made: list = []
    for low, high in sorted(stretches):
        if made and low <= made[-1][1] + near:
            made[-1][1] = max(made[-1][1], high)
        else:
            made.append([low, high])
    return [tuple(m) for m in made]


def dashes(low: float, high: float) -> list[tuple[float, float]]:
    """The dashes from low to high along a line: a whole number, with half a gap at each end."""
    n = max(1, round((high - low) / DASH_PX))
    step = (high - low) / n
    edge = step * (1 - DASH_SHARE) / 2
    return [(low + k * step + edge, low + (k + 1) * step - edge) for k in range(n)]


def bracket(end: np.ndarray, out: np.ndarray) -> np.ndarray:
    """The bracket at a mouth: a bar across the line, its arms turned along the open line. out is the unit vector
    away from the tunnel."""
    side = np.array([-out[1], out[0]]) * MOUTH_PX
    return np.array([end + side + out * ARM_PX, end + side, end - side, end - side + out * ARM_PX])


def _stretches(lines: dict, buried: list, near: float, px_per_m: float):
    """A generator that returns {(feature, which line): [(from, to, whether a gap)]}: the stretches to take out of
    the drawn lines."""
    placed: dict = {}
    for number, (category, feature, xy) in enumerate(buried):
        if number % PER_STEP == PER_STEP - 1:
            yield
        long = float(np.hypot(*np.diff(xy, axis=0).T).sum())
        if long == 0:
            continue
        samples = int(min(SAMPLES_MOST, max(5, long / SAMPLE_PX)))
        got = fitting.located(xy, lines[feature], near, samples)
        if got is not None and got[1] is not None:
            placed.setdefault((feature, got[0]), {}).setdefault(category, []).append(got[1:])
    touch = max(1.0, TOUCH_M * px_per_m)
    made: dict = {}
    for where, kinds in placed.items():
        # What is dashed is joined whatever its kind, and a gap never takes a part of it.
        culverts = joined(kinds.get("culvert", []), touch)
        short = [c for c in culverts if c[1] - c[0] <= CULVERT_SHORT_M * px_per_m]
        tunnels = joined(kinds.get("tunnel", []) + [c for c in culverts if c not in short], touch)
        found = [(a, b, False) for a, b in tunnels]
        found += [(a, b, True) for a, b in short if all(b <= c or a >= d for c, d in tunnels)]
        found = sorted(f for f in found if f[1] - f[0] >= fitting.LEAST_PX)
        if found:
            made[where] = found
    return made


def cut_steps(frame: dict, styles: list, lines: dict, buried: list, near: float, px_per_m: float, mouth_style: int):
    """A generator (P3-T24a) that returns the frame's line entries with the tunnels and culverts in buried, (category, feature, screen points) each,
    taken out of their features' lines, or {} where there are none. lines is each feature's lines as drawn
    (fitting.drawn_lines). The dashes' styles are added to styles."""
    import shapely

    out = yield from _stretches(lines, buried, near, px_per_m)
    if not out:
        return {}
    dashed_as: dict[int, int] = {}   # a line style -> the same with flat ends, so a dash is as long as it should be
    again: dict = {}                 # feature -> its new runs, (points, whether a dash)
    tunnels, owner, ends = [], [], []   # each tunnel's line and feature, and (its number, an end, the way out there)
    for number, feature in enumerate(dict.fromkeys(f for f, _k in out)):
        if number % PER_STEP == PER_STEP - 1:
            yield
        runs = again[feature] = []
        for k, line in enumerate(lines[feature]):
            points = shapely.get_coordinates(line)
            at = fitting.distances(points)
            reached = 0.0
            for low, high, gap in out.get((feature, k), ()):
                if low > reached + SLIVER_PX:
                    runs.append((fitting.piece_of(points, at, reached, low), False))
                reached = high
                if gap:
                    continue
                runs += [(fitting.piece_of(points, at, a, b), True) for a, b in dashes(low, high)]
                whole = fitting.piece_of(points, at, low, high)
                for end, inner in ((whole[0], min(low + 2.0, high)), (whole[-1], max(high - 2.0, low))):
                    way = end - [np.interp(inner, at, points[:, 0]), np.interp(inner, at, points[:, 1])]
                    size = np.hypot(*way)
                    if size > 0:
                        ends.append((len(tunnels), end, way / size))
                tunnels.append(shapely.linestrings(whole))
                owner.append(feature)
            if at[-1] > reached + SLIVER_PX:
                runs.append((fitting.piece_of(points, at, reached, at[-1]), False))

    yield
    coords, style, area, under = [], [], [], 0
    xy = np.asarray(frame["line_coords"], np.float64).reshape(-1, 2)
    starts, old_style = np.asarray(frame["line_runs"]).tolist(), np.asarray(frame["line_style"]).tolist()
    drawn = set()
    for k, feature in enumerate(frame["line_area"]):
        if feature not in again:
            made = [(xy[starts[k]:starts[k + 1]], False)]
        elif feature in drawn:
            continue
        else:   # all its lines together, where its first one was
            drawn.add(feature)
            made = again[feature]
        for points, dash in made:
            kind = old_style[k]
            if dash:
                if kind not in dashed_as:
                    dashed_as[kind] = len(styles)
                    styles.append({**styles[kind], "cap": "flat"})
                kind = dashed_as[kind]
            coords.append(points)
            style.append(kind)
            area.append(feature)
        if k < frame.get("lines_under", 0):
            under = len(coords)

    yield
    # The brackets, on top of the lines. Not where another tunnel carries on from the end.
    beyond = max(BEYOND_PX, BEYOND_M * px_per_m)
    every = np.array(tunnels, object)
    for number, end, way in ends:
        off = shapely.distance(every, shapely.points(end + way * beyond))
        off[number] = np.inf
        if off.min() < beyond / 2:
            continue
        coords.append(bracket(end, way))
        style.append(mouth_style)
        area.append(owner[number])
    coords = coords or [np.zeros((0, 2))]   # a stream that is all culvert
    return {"line_coords": np.concatenate(coords).ravel().astype(np.float32),
            "line_runs": np.concatenate([[0], np.cumsum([len(c) for c in coords if len(c)])]).astype(np.int32),
            "line_style": np.asarray(style, np.int32), "line_area": area, "line_styles": styles, "lines_under": under}
