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
                "trimmed": bool(frame.get("trimmed"))}


def walk(packs: list[Path], places: list[Place], scales=SCALES_KM, layer_ids=None, paint: bool = True,
         say=print) -> dict:
    """Every place at every scale: the whole drawing twice, nothing shown, and each layer alone. The figures,
    as written to the JSON file."""
    painter = _painter() if paint else None
    walker = Walker(packs, painter)
    try:
        layers = [layer for layer in walker.layers() if layer_ids is None or layer.id in layer_ids]
        result = {"packs": [p.name for p in packs], "size": list(SIZE), "painted": painter is not None,
                  "scales_km": list(scales), "slow_ms": SLOW_MS,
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
                 "all the places. Out of range means the scale is outside the layer's scale range now. Nothing "
                 "means it drew nothing in view.")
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
            out = "" if got[0]["layers"][layer_id]["in_range"] else " out of range"
            parts.append(f"{scale_words(km)} {ms(worst)}{out}")
        lines.append(f"{info['name']} ({layer_id}), {_range_words(info)}: {'; '.join(parts)}.")
    return lines


def tune_scales(pack_path: Path, others: list[Path], places: list[Place], out_folder: Path | None,
                scales=SCALES_KM, layer_ids=None, paint: bool = True, say=print) -> int:
    """Walk, report, and write the two files into out_folder (when given). Returns the exit code."""
    name = pack_path.stem
    say(f"Timing the drawing of {name} at {len(scales)} scales over {len(places)} places.")
    result = walk([pack_path, *others], places, scales, layer_ids, paint, say)
    result["pack"] = name
    lines = report(result, name)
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
