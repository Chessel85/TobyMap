"""mapdata tune-scales: where the drawing time goes at each scale (P5-T10a, DP246; DMT-5, VIS-1, NFR-1).

For the data manager, after a pack is built. Over chosen places (a city, the countryside, a coast, a border:
mapdata/config/tune_places.yaml), every scale from 250 metres to 1,000 kilometres is drawn as the application draws it,
and timed. Then each layer is drawn alone at each scale, whether or not the scale is in its scale range now, so it
shows which layers took the time, and which would cost little or much if their scale range changed.

Each drawing is timed in the core (choosing the shapes in view and projecting them) and, when PySide6 is
installed, painted with Qt on an image the size of the desktop map, as the desktop does. Each drawing starts with
no pack tile read: the tile cache is emptied first, as after a jump, so a layer's time includes reading and
decoding its pack tiles, which is most of it. An untimed drawing first at each scale keeps the disk's own first
read out of the figures. The whole drawing is also timed again straight after, with its pack tiles read. A layer's
time is its drawing alone less the drawing with nothing shown, which every drawing costs.

Each drawing also counts the features in view, each counted once however many shapes, lines or places it
is drawn as. In view is what the shown-from stage calls a view, a square twice the scale across, centred where
you are; the window shows more round it. A layer with more than about 25 features in view is cluttered (the PO, 14 December 2026: such as 25
bins, 25 bus stops, 25 lakes or 25 minor roads), so the suggested scale ranges (P5-T10b) of area layers are held
to that as well as to the time allowed (P5-T10d). Points and lines are already held to about 25 a view, feature
by feature, by their shown from scale (the shown-from stage); a view that straddles its grid squares holds a few
more, so their counts are said but do not narrow the whole layer.

Output is plain lines (DMT-2): said as it goes, and written with the figures for P5-T10b into the pack's output
folder, "<pack> scale timings.txt" and "<pack> scale timings.json".
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

import yaml

CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"
PLACES_FILE = CONFIG_DIR / "tune_places.yaml"
SCALES_KM = (0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 25.0, 50.0, 100.0, 250.0, 500.0, 1000.0)
SIZE = (900, 760)        # the desktop map at the window's usual size, as tools/time_drawing.py
SLOW_MS = 5000.0         # a layer alone slower than this is not drawn at the wider scales after it
TOP = 3                  # the layers named for each scale
ALLOWED_MS = 500.0      # the time allowed for a layer drawn alone, from no pack tile read, at the slowest place
MOST = 25               # the most features of one layer in view before it is cluttered (P5-T10d)
ACCEPT_NOTE = "# Scale ranges accepted from mapdata tune-scales"


@dataclass(frozen=True)
class Place:
    name: str
    kind: str
    lat: float
    lon: float

    def words(self) -> str:
        return f"{self.name}, {self.kind}" if self.kind else self.name


def load_places(pack_name: str, path: Path = PLACES_FILE) -> list[Place]:
    """The places listed for a pack in the places file; none when the pack is not listed."""
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return [Place(str(p["name"]), str(p.get("kind", "")), float(p["lat"]), float(p["lon"]))
            for p in data.get(pack_name) or []]


def middle_of(pack_path: Path) -> Place:
    """The middle of a pack's coverage, for a pack the places file does not list (0, 0 for a world pack)."""
    from mapcore.packs.pack import Pack
    from mapcore.store.packs_combined import coverage_of

    pack = Pack(pack_path, check_app=False)
    try:
        cov = coverage_of(pack)
    finally:
        pack.close()
    if cov is None or cov.bbox is None:
        return Place("The middle of the map", "", 0.0, 0.0)
    west, south, east, north = cov.bbox
    return Place("The middle of the pack's coverage", "", round((south + north) / 2, 4), round((west + east) / 2, 4))


def parse_at(text: str) -> Place:
    """--at "lat,lon" as a place."""
    lat, lon = (float(v) for v in text.replace(" ", "").split(","))
    return Place(f"{lat}, {lon}", "your place", lat, lon)


def scale_words(km: float) -> str:
    """A scale as the report says it: metres below 1 km, such as "250 m"; kilometres from 1 km, such as "2.5 km"."""
    return f"{km * 1000:g} m" if km < 1 else f"{km:,g} km"


def ms(value: float) -> str:
    return f"{value:,.0f} ms"


# Drawing ----------------------------------------------------------------------------------------------------------

def _painter():
    """A function that paints a frame with Qt on an image the size of the map and returns the time in ms, or None
    when PySide6 cannot be loaded (the core's part is still timed)."""
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    try:
        from PySide6.QtGui import QImage, QPainter
        from PySide6.QtWidgets import QApplication

        from desktop.map_widget import paint_scene
    except ImportError:
        return None
    app = QApplication.instance() or QApplication([])

    def paint(frame) -> float:
        image = QImage(SIZE[0], SIZE[1], QImage.Format.Format_ARGB32_Premultiplied)
        start = time.perf_counter()
        painter = QPainter(image)
        paint_scene(painter, frame)
        painter.end()
        return (time.perf_counter() - start) * 1000

    paint.app = app   # kept alive while painting
    return paint


class _Nothing:
    """No layer at all: the drawing's own cost, the globe and the frame round it, and reading the list of what
    each pack tile in view holds, which every drawing at that scale reads, whatever is shown."""
    id = ""
    geometry = "none"
    min_size = 0.0


class Walker:
    """A session over the packs, moved to each place and scale and drawn, whole or one layer alone."""

    def __init__(self, packs: list[Path], paint):
        from mapcore.session import MapSession

        self.session = MapSession(packs=list(packs), saved_state={"lat": 0.0, "lon": 0.0, "zoom_m": 25_000})
        self.session.start()
        self.paint = paint
        visible = self.session.visible
        self._shown, self._widths = visible.shown_layers, visible.min_widths

    def close(self) -> None:
        self.session.store.close()

    def layers(self) -> list:
        """Every layer from the packs, in the layers list's order (not TobyMap's own, such as Bookmarks)."""
        return [layer for layer in self.session.layers.layers() if not layer.own]

    def go(self, place: Place, km: float) -> None:
        from mapcore.world.state import nearest_index

        world = self.session.world
        world.lat, world.lon = place.lat, place.lon
        world.zoom_index = nearest_index(world.zoom_list, km * 1000.0)

    def draw(self, alone=None, cold: bool = True) -> dict:
        """One drawing at the place and scale now. alone is a layer drawn by itself, its scale range set aside
        (the size rule and each feature's shown from scale still apply); None draws as the application does.
        cold empties the tile cache first."""
        s = self.session
        visible = s.visible
        if alone is not None:
            visible.shown_layers = lambda zoom_m: frozenset((alone.id,))
            visible.min_widths = (lambda zoom_m: {alone.id: alone.min_size * zoom_m / 1000.0}) \
                if alone.geometry == "area" else (lambda zoom_m: {})
        if cold:
            s.store.cache.clear()
            s._scene = None   # the features' facts are read again too
        try:
            frame = s.scene(*SIZE)
        finally:
            visible.shown_layers, visible.min_widths = self._shown, self._widths
        paint_ms = self.paint(frame) if self.paint else 0.0
        return {"core_ms": round(frame["project_ms"], 1), "paint_ms": round(paint_ms, 1),
                "ms": round(frame["project_ms"] + paint_ms, 1), "points": int(frame["points"]),
                "markers": int(len(frame["marker_coords"]) // 2),
                "features": features_in(frame), "trimmed": bool(frame.get("trimmed"))}


def features_in(frame: dict) -> int:
    """The features a drawing holds in view, each counted once, however many shapes, runs of a line or markers it
    is drawn as (P5-T10d). In view is what the shown-from stage calls a view: a square twice the scale across,
    centred where you are, so a layer held to 25 a view there counts about 25 here. The window round it shows
    more. An area or line is in view when its box on the map meets the square; a place, when it is inside it. An
    area drawn only as the current feature's outline is not counted."""
    import numpy as np

    from mapcore.render.scene import CLEAR_STYLE, ZOOM_RADIUS_PX

    cx, cy, half = frame["width"] / 2, frame["height"] / 2, ZOOM_RADIUS_PX
    found: set = set()

    def meets(xy, starts, ends, ids, skip=None):
        for i, ident in enumerate(ids):
            if ident in found or (skip is not None and skip(i)) or ends[i] <= starts[i]:
                continue
            part = xy[starts[i]:ends[i]]
            if (part[:, 0].min() <= cx + half and part[:, 0].max() >= cx - half
                    and part[:, 1].min() <= cy + half and part[:, 1].max() >= cy - half):
                found.add(ident)

    areas = frame.get("shape_area") or []
    if areas:
        xy = np.asarray(frame["coords"], np.float64).reshape(-1, 2)
        rings, shapes = np.asarray(frame["rings"], np.intp), np.asarray(frame["shapes"], np.intp)
        styles = frame.get("shape_style")
        meets(xy, rings[shapes[:-1]], rings[shapes[1:]], areas,
              None if styles is None else (lambda i: int(styles[i]) == CLEAR_STYLE))
    lines = frame.get("line_area") or []
    if lines:
        xy = np.asarray(frame["line_coords"], np.float64).reshape(-1, 2)
        runs = np.asarray(frame["line_runs"], np.intp)
        meets(xy, runs[:-1], runs[1:], lines)
    marks = frame.get("marker_area") or []
    if marks:
        xy = np.asarray(frame["marker_coords"], np.float64).reshape(-1, 2)
        inside = (np.abs(xy[:, 0] - cx) <= half) & (np.abs(xy[:, 1] - cy) <= half)
        found.update(m for m, ok in zip(marks, inside.tolist()) if ok)
    return len(found)


def walk(packs: list[Path], places: list[Place], scales=SCALES_KM, layer_ids=None, paint: bool = True,
         say=print) -> dict:
    """Every place at every scale: the whole drawing twice, nothing shown, and each layer alone. The figures,
    as written to the JSON file."""
    painter = _painter() if paint else None
    walker = Walker(packs, painter)
    try:
        layers = [layer for layer in walker.layers() if layer_ids is None or layer.id in layer_ids]
        result = {"packs": [p.name for p in packs], "size": list(SIZE), "painted": painter is not None,
                  "scales_km": list(scales), "slow_ms": SLOW_MS, "most": MOST,
                  "layers": {layer.id: {"name": layer.name, "geometry": layer.geometry,
                                        "min_zoom_m": layer.min_zoom_m, "max_zoom_m": layer.max_zoom_m}
                             for layer in layers},
                  "places": []}
        for place in places:
            say(f"{place.words()}, {place.lat}, {place.lon}.")
            rows, too_slow = [], {}
            for km in scales:
                start = time.perf_counter()
                walker.go(place, km)
                walker.draw()   # untimed: the disk's own first read of these pack tiles is not counted
                row = {"km": km, "first": walker.draw(), "again": walker.draw(cold=False),
                       "empty": walker.draw(alone=_Nothing), "layers": {}, "not_drawn": {}}
                for layer in layers:
                    if layer.id in too_slow:
                        row["not_drawn"][layer.id] = too_slow[layer.id]
                        continue
                    got = walker.draw(alone=layer)
                    got["in_range"] = layer.in_zoom(km * 1000.0)
                    row["layers"][layer.id] = got
                    if got["ms"] > SLOW_MS:
                        too_slow[layer.id] = km
                rows.append(row)
                say(f"Scale {scale_words(km)}: {ms(row['first']['ms'])}. Timed in "
                    f"{time.perf_counter() - start:.0f} seconds.")
            result["places"].append({"name": place.name, "kind": place.kind, "lat": place.lat, "lon": place.lon,
                                     "scales": rows})
        return result
    finally:
        walker.close()


# The report -------------------------------------------------------------------------------------------------------

def _range_words(info: dict) -> str:
    low, high = info.get("min_zoom_m") or 0.0, info.get("max_zoom_m")
    if not low and high is None:
        return "shown at every scale now"
    if not low:
        return f"shown now up to {scale_words(high / 1000.0)}"
    if high is None:
        return f"shown now from {scale_words(low / 1000.0)} outwards"
    return f"shown now from {scale_words(low / 1000.0)} to {scale_words(high / 1000.0)}"


def extra(row: dict, layer_id: str) -> float:
    """A layer's time alone over the drawing with nothing shown: what the layer itself costs."""
    return max(0.0, row["layers"][layer_id]["ms"] - row["empty"]["ms"])


def drew(got: dict) -> bool:
    """Whether a drawing held anything: a shape's points or a place's marker."""
    return bool(got["points"] or got["markers"])


def _named(result: dict, ids_times) -> str:
    return ", ".join(f"{result['layers'][i]['name']} {ms(t)}" for i, t in ids_times)


def report(result: dict, pack_name: str) -> list[str]:
    """The figures in plain lines, for a screen reader (DMT-2): a heading line for each place, a line for each
    scale, then a line for each layer."""
    painted = "the core's part and painting with Qt" if result["painted"] else \
        "the core's part only: PySide6 could not be loaded, so nothing was painted"
    lines = [f"Scale timings for {pack_name}",
             f"Packs drawn: {', '.join(result['packs'])}. Map {result['size'][0]} by {result['size'][1]} pixels. "
             f"Each time is {painted}, starting with no pack tile read, unless it says again.",
             "For each scale: the whole drawing; the drawing with nothing shown, which every drawing costs, as it "
             "reads the list of what each pack tile in view holds; then "
             "the layers in their scale range that took the most time, and the slowest layers outside their scale "
             "range now, which are not drawn there today. A layer's time is its drawing alone less the drawing "
             "with nothing shown. Layers share pack tiles, so their times add up to more than the whole "
             "drawing's.", ""]
    for place in result["places"]:
        lines.append(f"{place['name']}" + (f", {place['kind']}" if place["kind"] else ""))
        for row in place["scales"]:
            first, again = row["first"], row["again"]
            text = (f"Scale {scale_words(row['km'])}: {ms(first['ms'])}, painting {ms(first['paint_ms'])} of it; "
                    f"{ms(again['ms'])} again; {first['points']:,} points and {first['markers']:,} places marked; nothing shown {ms(row['empty']['ms'])}.")
            if first["trimmed"]:
                text += " The drawing's limit left features out."
            inside = sorted(((i, extra(row, i)) for i, v in row["layers"].items() if v["in_range"] and drew(v)),
                            key=lambda x: -x[1])[:TOP]
            outside = sorted(((i, extra(row, i)) for i, v in row["layers"].items()
                              if not v["in_range"] and drew(v)), key=lambda x: -x[1])[:TOP]
            text += f" Took the time: {_named(result, inside)}." if inside else " No layer in range drew anything."
            if outside:
                text += f" Outside their scale range: {_named(result, outside)}."
            lines.append(text)
        lines.append("")
    lines.append("Layer by layer")
    lines.append("Each layer drawn alone, less the drawing with nothing shown: its slowest time at each scale over "
                 "all the places, and the most of its features in view at any place. Out of range means the scale "
                 "is outside the layer's scale range now. Nothing means it drew nothing in view.")
    for layer_id, info in result["layers"].items():
        parts = []
        for k, km in enumerate(result["scales_km"]):
            rows = [place["scales"][k] for place in result["places"]]
            got = [r for r in rows if layer_id in r["layers"]]
            skipped = [r["not_drawn"][layer_id] for r in rows if layer_id in r["not_drawn"]]
            if not got:
                parts.append(f"{scale_words(km)} not drawn, over {SLOW_MS / 1000:g} seconds at "
                             f"{scale_words(min(skipped))}" if skipped else f"{scale_words(km)} not drawn")
                continue
            if not any(drew(r["layers"][layer_id]) for r in got):
                parts.append(f"{scale_words(km)} nothing")
                continue
            worst = max(extra(r, layer_id) for r in got)
            counts = [r["layers"][layer_id]["features"] for r in got if "features" in r["layers"][layer_id]]
            seen = f", {max(counts):,} in view" if counts else ""
            out = "" if got[0]["layers"][layer_id]["in_range"] else " out of range"
            parts.append(f"{scale_words(km)} {ms(worst)}{seen}{out}")
        lines.append(f"{info['name']} ({layer_id}), {_range_words(info)}: {'; '.join(parts)}.")
    return lines


def config_ranges(pack_name: str, config_dir: Path = CONFIG_DIR) -> dict | None:
    """Each layer's scale range now in the pack's settings, as (min_zoom_m, max_zoom_m), with any accepted
    before; None when there is no settings file for the pack."""
    from mapdata.pipeline.errors import BuildStopped
    from mapdata.pipeline.settings import load_pack

    try:
        pack = load_pack(pack_name, config_dir)
    except BuildStopped:
        return None
    return {k: (dict(v.shown).get("min_zoom_m") or 0.0, dict(v.shown).get("max_zoom_m"))
            for k, v in pack.layers.items()}


def tune_scales(pack_path: Path, others: list[Path], places: list[Place], out_folder: Path | None,
                scales=SCALES_KM, layer_ids=None, paint: bool = True, say=print, allowed_ms: float = ALLOWED_MS,
                widen: bool = False, most: int = MOST) -> int:
    """Walk, report with the suggested scale ranges, and write the two files into out_folder (when given).
    Returns the exit code."""
    name = pack_path.stem
    say(f"Timing the drawing of {name} at {len(scales)} scales over {len(places)} places.")
    result = walk([pack_path, *others], places, scales, layer_ids, paint, say)
    result["pack"] = name
    lines = report(result, name)
    lines += ["", *suggestion_lines(suggest(result, config_ranges(name), allowed_ms, widen, most), name, allowed_ms,
                                    widen, most)]
    say("")
    for line in lines:
        say(line)
    if out_folder is not None:
        out_folder.mkdir(parents=True, exist_ok=True)
        text = out_folder / f"{name} scale timings.txt"
        text.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        figures = out_folder / f"{name} scale timings.json"
        figures.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
        say("")
        say(f"Written: {text}")
        say(f"Written: {figures}")
    return 0


# Suggested scale ranges (P5-T10b) -----------------------------------------------------------------------------------



@dataclass(frozen=True)
class Suggestion:
    layer_id: str
    name: str
    now_m: float | None       # the farthest scale the layer is shown at now, in metres; None for no limit
    suggested_m: float | None  # the suggested farthest scale; None when there is no suggestion
    why: str                   # the reason, in words


def _cost(result: dict, layer_id: str, k: int) -> tuple[float, bool, str]:
    """A layer's slowest time alone at the k-th scale over the places, whether it drew anything there, and the
    place it was slowest at. Not drawn, as it was too slow at a closer scale, is taken as no end of time."""
    worst, drew_any, where = 0.0, False, ""
    for place in result["places"]:
        row = place["scales"][k]
        if layer_id in row.get("not_drawn", {}):
            return float("inf"), True, place["name"]
        if layer_id in row["layers"]:
            got = row["layers"][layer_id]
            drew_any = drew_any or drew(got)
            t = extra(row, layer_id)
            if drew(got) and t >= worst:
                worst, where = t, place["name"]
    return worst, drew_any, where


def _count(result: dict, layer_id: str, k: int) -> tuple[int | None, str]:
    """The most features of a layer in view at the k-th scale over the places, and the place; None when the
    timings were made before features were counted, or the layer was not drawn there (P5-T10d)."""
    most, where = None, ""
    for place in result["places"]:
        got = place["scales"][k]["layers"].get(layer_id)
        if got is not None and "features" in got and (most is None or got["features"] > most):
            most, where = got["features"], place["name"]
    return most, where


def _showed(n: int, km: float, where: str) -> str:
    return f"at {scale_words(km)} it showed {n:,} features in view" + (f" at {where}" if where else "")


def _took(cost: float, km: float, where: str) -> str:
    if cost == float("inf"):
        return f"at {scale_words(km)} it was not drawn, as it took over {SLOW_MS / 1000:g} seconds closer in"
    return f"at {scale_words(km)} it took {ms(cost)}" + (f" at {where}" if where else "")


def suggest(result: dict, ranges: dict | None = None, allowed_ms: float = ALLOWED_MS,
            widen: bool = False, most: int = MOST) -> list[Suggestion]:
    """For each layer, the widest of the scales timed at which it, and every scale closer in, took no more than
    allowed_ms alone at the slowest place, and, for an area layer, had no more than most of its features in view
    at the place with the most (P5-T10d). Narrower when the layer took longer, or showed more, inside its scale range now, even when
    it drew fast; wider, only with widen, when it drew something farther out within both. ranges is each layer's
    (min_zoom_m, max_zoom_m) now, from the pack's settings; the timings' own when not given. Timings made before
    features were counted are held to the time alone."""
    ranges = ranges or {k: (v.get("min_zoom_m") or 0.0, v.get("max_zoom_m")) for k, v in result["layers"].items()}
    out = []
    for layer_id, info in result["layers"].items():
        if layer_id not in ranges:
            continue
        low, high = ranges[layer_id]
        top = float("inf") if high is None else high
        counted = info.get("geometry", "area") == "area"   # points and lines: see the module's notes
        scales = [(k, km) for k, km in enumerate(result["scales_km"]) if km * 1000.0 >= (low or 0.0)]
        inside = [(k, km) for k, km in scales if km * 1000.0 <= top]
        last_fit, why = None, None
        for k, km in inside:
            cost, _, where = _cost(result, layer_id, k)
            n, at = _count(result, layer_id, k) if counted else (None, "")
            slow, many = cost > allowed_ms, n is not None and n > most
            if slow and many:
                why = ("both", f"{_took(cost, km, where)}, and showed {n:,} features in view"
                       + (f" at {at}" if at else ""))
            elif slow:
                why = ("slow", _took(cost, km, where))
            elif many:
                why = ("many", _showed(n, km, at))
            if why is not None:
                break
            last_fit = km
        if why is not None:
            kind, words = why
            if last_fit is None:
                over = {"slow": "over the time allowed", "many": f"over {most} features in view",
                        "both": f"over the time allowed and over {most} features in view"}[kind]
                out.append(Suggestion(layer_id, info["name"], high, None,
                                      f"{over} even at the closest scale timed in its range: {words}; no suggestion"))
            else:
                lead = "narrower for clarity" if kind == "many" else "narrower"
                out.append(Suggestion(layer_id, info["name"], high, last_fit * 1000.0, f"{lead}, as {words}"))
            continue
        if not widen or high is None:
            continue
        farther, stop = None, ""
        for k, km in scales:
            if km * 1000.0 <= top:
                continue
            cost, drew_any, where = _cost(result, layer_id, k)
            n, at = _count(result, layer_id, k) if counted else (None, "")
            if cost > allowed_ms:
                stop = f"; {_took(cost, km, where)}"
                break
            if n is not None and n > most:
                stop = f"; {_showed(n, km, at)}"
                break
            if not drew_any:
                break
            farther = (km, cost, where, n)
        if farther is not None:
            km, cost, where, n = farther
            seen = f" and showed at most {n:,} features in view" if n is not None else ""
            out.append(Suggestion(layer_id, info["name"], high, km * 1000.0,
                                  f"wider, as {_took(cost, km, where)}{seen}{stop}"))
    return out


def _up_to(m: float | None) -> str:
    return "at every scale" if m is None else f"up to {scale_words(m / 1000.0)}"


def suggestion_lines(suggestions: list[Suggestion], pack_name: str, allowed_ms: float, widen: bool,
                     most: int = MOST) -> list[str]:
    """The suggestions in plain lines (DMT-2)."""
    lines = [f"Suggested scale ranges for {pack_name}",
             f"Each layer drawn alone is allowed {ms(allowed_ms)}, starting with no pack tile read, at the slowest "
             f"place, and an area layer no more than {most} features of it in view at the place with the most, as "
             "more is cluttered. A layer that took longer, or showed more, inside its scale range now is suggested "
             "a narrower one, even when it drew fast: the widest scale timed at which it, and every scale closer "
             "in, kept within both. Points and lines are held to about 25 a view already, feature by feature, by "
             "their shown from scale, so their features in view are said above but do not narrow their ranges. "
             + ("A layer that kept within both farther out, and drew something there, is suggested a wider one."
                if widen else "Wider ranges are suggested only when asked for, with --widen.")]
    changes = [s for s in suggestions if s.suggested_m is not None]
    if not changes:
        lines.append("No change is suggested: every layer kept within the time allowed and the features in view "
                     "in its scale range.")
    for s in changes:
        lines.append(f"{s.name} ({s.layer_id}): shown now {_up_to(s.now_m)}; suggested {_up_to(s.suggested_m)}. "
                     f"{s.why[0].upper()}{s.why[1:]}.")
    for s in suggestions:
        if s.suggested_m is None:
            lines.append(f"{s.name} ({s.layer_id}): {s.why}.")
    if changes:
        lines.append(f"Nothing is changed until you accept. To accept them all into the pack's settings, "
                     f"mapdata/config/packs/{pack_name}.yaml: python -m mapdata tune-scales {pack_name} --accept. "
                     f"To accept some: --accept followed by their ids, such as --accept {changes[0].layer_id}. "
                     "The next build then runs only its shown-from and write stages again.")
    return lines


def _metres(value: float) -> str:
    return f"{value:g}" if value < 1e6 else f"{value:.0f}"


def accept(pack_name: str, suggestions: list[Suggestion], chosen: set[str] | None, config_dir: Path = CONFIG_DIR,
           today: str | None = None) -> list[str]:
    """Write the suggestions chosen (all when chosen is None) into the pack's settings file as its scale_ranges,
    keeping those accepted before for other layers. A range the same as the layer file's is taken out. The file
    is checked by loading it, and put back as it was if it does not load. Returns the lines to say."""
    import datetime as dt

    from mapdata.pipeline.errors import BuildStopped
    from mapdata.pipeline.settings import load_layers, load_pack

    pack = load_pack(pack_name, config_dir)
    own = load_layers(list(pack.data["layer_groups"]), config_dir)
    changes = {s.layer_id: s for s in suggestions if s.suggested_m is not None}
    if chosen is not None:
        unknown = sorted(chosen - set(changes))
        if unknown:
            return [f"No suggestion to accept for {', '.join(unknown)}. The layers with one are: "
                    f"{', '.join(changes) or 'none'}. Nothing was changed."]
        changes = {k: v for k, v in changes.items() if k in chosen}
    if not changes:
        return ["There is no suggestion to accept. Nothing was changed."]
    today = today or f"{dt.date.today():%d %B %Y}".lstrip("0")
    ranges = {k: dict(v) for k, v in (pack.data.get("scale_ranges") or {}).items()}
    notes = {}
    said = []
    for layer_id, s in changes.items():
        file_low = dict(own[layer_id].shown).get("min_zoom_m") or 0.0
        file_high = dict(own[layer_id].shown).get("max_zoom_m")
        entry = {k: v for k, v in ranges.get(layer_id, {}).items() if k == "min_zoom_m"}
        entry["max_zoom_m"] = s.suggested_m
        if (entry.get("min_zoom_m") or 0.0) == file_low and s.suggested_m == file_high:
            ranges.pop(layer_id, None)
            said.append(f"{s.name} ({layer_id}): back to its layer file's range, {_up_to(file_high)}.")
            continue
        ranges[layer_id] = entry
        notes[layer_id] = f"accepted {today}; the layer file's is {_up_to(file_high)}"
        said.append(f"{s.name} ({layer_id}): now shown {_up_to(s.suggested_m)}.")
    old = pack.path.read_bytes()
    text = old.decode("utf-8")
    eol = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(eol)
    kept, n = [], 0   # the file without the block written before: the note, scale_ranges and its lines
    while n < len(lines):
        if lines[n].startswith(ACCEPT_NOTE):
            n += 1
            while n < len(lines) and lines[n].startswith("#"):
                n += 1
            continue
        if lines[n].startswith("scale_ranges:"):
            n += 1
            while n < len(lines) and lines[n].startswith(" "):
                n += 1
            continue
        kept.append(lines[n])
        n += 1
    block = []
    if ranges:
        block = [f"{ACCEPT_NOTE} (P5-T10b), in metres, in place of the layer files'   # region:",
                 "# ranges for this pack only. Take a line out to go back to the layer file's range.   # region:",
                 "scale_ranges:   # region: tuned on this pack's own data"]
        for layer_id, entry in ranges.items():
            fields = ", ".join(f"{k}: {'null' if v is None else _metres(float(v))}" for k, v in entry.items())
            note = notes.get(layer_id) or _old_note(lines, layer_id)
            block.append(f"  {layer_id}: {{{fields}}}   # region:" + (f" {note}" if note else ""))
    at = next(i for i, line in enumerate(kept) if line.startswith("stages:"))
    new = eol.join(kept[:at] + block + kept[at:])
    pack.path.write_bytes(new.encode("utf-8"))
    try:
        load_pack(pack_name, config_dir)
    except BuildStopped as exc:
        pack.path.write_bytes(old)
        return [f"The settings file would not load after the change, so it was put back as it was: {exc}"]
    return [f"Written into {pack.path.name}:", *said,
            "The next build of the pack runs its shown-from and write stages again, and keeps the rest."]


def _old_note(lines: list[str], layer_id: str) -> str:
    """The note on a range accepted before, kept when the file is written again."""
    for line in lines:
        if line.startswith(f"  {layer_id}: {{") and "# region:" in line:
            return line.split("# region:", 1)[1].strip()
    return ""


def load_figures(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
