"""Stage "shown-from": the scale each point and line is shown from (P4-T17bh, DP237; NAV-13, INF-10, VIS-1).

A layer's scale range, set by hand in the layer files, switches the whole layer: Villages, suburbs and hamlets at
Scale 25 kilometres and closer. A view of 50 km across Somerset then holds thousands of places. Areas have the size
rule; points and lines had nothing like it. This stage gives each feature of a point or line layer its shown from
scale, the widest scale at which it is shown, as shown_from_km in its record, which the writing stage puts in the
pack's feature table too. The core shows a feature only at that scale or closer.

How it is worked out, for each layer the importance record (mapdata/config/importance.yaml) can rank:

1. Each feature is ranked by importance: for places, type then population; for roads and railways, class then
   length; for rivers and streams, length; for points of interest, type then whether they have a name of their own.
   Features still equal are put in an order spread evenly across the map, from their identifiers.
2. From the widest scale to the closest, the map is cut into grid squares the size of a view at that scale (twice
   the scale across: a view at Scale 25 kilometres is about 50 km across). In each square, the most important
   features not yet kept are kept, until the square holds per_view of them (25 unless a layer file says otherwise),
   counting those kept at wider scales. Each feature kept at a scale is shown from that scale.
3. At the closest scale every feature left is kept, so everything is shown when close enough.

The scales are the application's own, metric and imperial together (mapcore/defaults.yaml), so a view at either
holds about per_view features. Each is stored rounded up to a whole metre: 100 yards, 91.44 metres, as 0.092 km.

A layer whose features the record cannot tell apart, such as benches and bins, all equal, is given no shown from
scale: its density is measured instead, the 95th percentile of the 1 km squares that hold any of its features, and
the widest scale at which a view would hold about per_view features is suggested for the whole layer, in the report.

The report, "shown from.txt" and "shown from.json", lists for each layer its features shown at 2.5, 25 and 250
kilometres and any suggested scale range; the build's quality report repeats it. Areas keep the size rule, and get
nothing here. The shapes and relationships pass through unchanged.
"""
from __future__ import annotations

import json
import math
import zlib
from pathlib import Path

import numpy as np
import shapely
import yaml

from mapdata.pipeline import features
from mapdata.pipeline.errors import BuildStopped
from mapdata.paths import CONFIG_DIR

RECORD = "importance.yaml"
REPORT = "shown from.txt"
REPORT_JSON = "shown from.json"
REL_FILE = "relationships.json"
REPORT_SCALES_KM = (2.5, 25.0, 250.0)   # the scales the report counts at (P4-T17bh)
DENSITY_SQUARE_KM = 1.0    # the squares a layer's density is measured in
DENSITY_PERCENTILE = 95
CELLS_ACROSS = 2      # grid squares across a view: each holds a quarter of per_view, so the features spread evenly
VIEW_SAMPLES = 2000   # views the report counts in, at each scale
KM_PER_DEG = 111.195       # on the mean sphere: near enough to cut the map into grid squares
MEASURES = ("type", "population", "elevation", "length", "named", "wikidata", "sitelinks")


# Settings -----------------------------------------------------------------------------------------------------------

def record_path(config_dir: Path | None = None) -> Path:
    return (config_dir or CONFIG_DIR) / RECORD


def load_record(path: Path | None = None) -> dict:
    """The importance record, checked: each layer's "by" names only known measures, and "types" is a list."""
    path = path or record_path()
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError:
        raise BuildStopped(f"The importance record {path} is missing.") from None
    layers = data.get("layers") or {}
    for layer, entry in layers.items():
        by = list((entry or {}).get("by") or [])
        unknown = [m for m in by if m not in MEASURES]
        if unknown:
            raise BuildStopped(f"The importance record gives the layer {layer} the measure {', '.join(unknown)}, "
                               f"which the shown-from stage does not know. The measures are: {', '.join(MEASURES)}.")
        if "type" in by and not isinstance(entry.get("types"), list):
            raise BuildStopped(f"The importance record ranks the layer {layer} by type but gives no list of types.")
    share = float(data.get("apart_share", 0.9))
    if not 0 < share <= 1:
        raise BuildStopped(f"The importance record has apart_share: {share}; use a number above 0 and up to 1.")
    return {"apart_share": share, "layers": {str(k): dict(v or {}) for k, v in layers.items()}}


def scales_m() -> list[float]:
    """The application's scales in metres, metric and imperial together, widest first (mapcore/defaults.yaml)."""
    from mapcore.world.state import DEFAULT_ZOOMS, _imperial_metres

    data = yaml.safe_load((Path(__file__).resolve().parents[2] / "mapcore" / "defaults.yaml").read_text(
        encoding="utf-8")) or {}
    found = set(float(z) for z in data.get("zoom_list_m", DEFAULT_ZOOMS))
    if data.get("zoom_list_imperial"):
        found |= set(float(z) for z in _imperial_metres(data["zoom_list_imperial"]))
    return sorted(found, reverse=True)


def stored_km(scale_m: float) -> float:
    """A scale as shown_from_km: rounded up to a whole metre, so a zoom of exactly that scale shows the feature."""
    return math.ceil(scale_m - 1e-9) / 1000.0


def fingerprint_extra(stage: dict) -> dict:
    """The importance record and the application's scales are part of what the stage reads."""
    return {"importance": load_record(), "scales": scales_m()}


# Ranking ------------------------------------------------------------------------------------------------------------

def has_own_name(record: dict) -> bool:
    """Whether a feature has a name of its own: not empty, not its type's words ("Bench" for a bench), and not
    "Unnamed ..." (the stages' words for a feature OpenStreetMap gives no name)."""
    name = str(record.get("name") or "").strip().lower()
    kind = str(record.get("type") or "").strip().lower()
    return bool(name) and name != kind and not name.startswith("unnamed")


def population_of(record: dict) -> float:
    value = record.get("population")
    if value is None:
        value = ((record.get("facts") or {}).get("population") or {}).get("value")
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def line_lengths_km(geoms: list) -> np.ndarray:
    """Each shape's length in km on the mean sphere, near enough to rank lines; 0 for a point."""
    out = np.zeros(len(geoms))
    if not len(geoms):
        return out
    parts, of = shapely.get_parts(np.asarray(geoms, dtype=object), return_index=True)
    coords, part = shapely.get_coordinates(parts, return_index=True)
    if len(coords) < 2:
        return out
    lon, lat = np.radians(coords[:, 0]), np.radians(coords[:, 1])
    same = part[1:] == part[:-1]
    dlat, dlon = lat[1:] - lat[:-1], (lon[1:] - lon[:-1] + math.pi) % (2 * math.pi) - math.pi
    h = np.sin(dlat / 2) ** 2 + np.cos(lat[1:]) * np.cos(lat[:-1]) * np.sin(dlon / 2) ** 2
    seg = 2 * np.arcsin(np.sqrt(np.clip(h, 0, 1))) * 6371.0088
    np.add.at(out, of[part[1:][same]], seg[same])
    return out


def rank_keys(records: list[dict], lengths: np.ndarray, entry: dict) -> list[np.ndarray]:
    """For each measure of the layer's "by", in order, an array where less is more important."""
    keys = []
    order = {str(t): k for k, t in enumerate(entry.get("types") or [])}
    for measure in entry.get("by") or []:
        if measure == "type":
            keys.append(np.array([order.get(str(r.get("type")), len(order)) for r in records], dtype=np.float64))
        elif measure == "population":
            keys.append(-np.array([population_of(r) for r in records]))
        elif measure == "elevation":
            keys.append(-np.array([float(r.get("elevation_m") or 0.0) for r in records]))
        elif measure == "length":
            keys.append(-np.round(lengths, 3))
        elif measure == "named":
            keys.append(np.array([0.0 if has_own_name(r) else 1.0 for r in records]))
        elif measure == "wikidata":
            keys.append(np.array([0.0 if r.get("wikidata") else 1.0 for r in records]))
        elif measure == "sitelinks":
            keys.append(-np.array([float(r.get("sitelinks") or 0) for r in records]))
    return keys


def spread(ids: list[str]) -> np.ndarray:
    """An order for features otherwise equal, the same at every build, with no tie to their names or places, so
    those kept from a crowd of equals are spread evenly."""
    return np.array([zlib.crc32(i.encode("utf-8")) for i in ids], dtype=np.int64)


def importance_order(keys: list[np.ndarray], ids: list[str]) -> np.ndarray:
    """The features' indexes, most important first."""
    return np.lexsort([spread(ids), *reversed(keys)]).astype(np.intp)


def told_apart(keys: list[np.ndarray], share: float) -> bool:
    """Whether the measures tell the features apart: no single set of values holds more than `share` of them."""
    if not keys or not len(keys[0]):
        return False
    rows = np.stack(keys, axis=1)
    _values, counts = np.unique(rows, axis=0, return_counts=True)
    return counts.max() <= share * len(rows)


# The grid ------------------------------------------------------------------------------------------------------------

def plane_km(lon: np.ndarray, lat: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """An equal-area plane in km (sinusoidal), to cut the map into grid squares of one size everywhere."""
    return lon * KM_PER_DEG * np.cos(np.radians(lat)), lat * KM_PER_DEG


def square_keys(x: np.ndarray, y: np.ndarray, side_km: float) -> np.ndarray:
    ix = np.floor(x / side_km).astype(np.int64)
    iy = np.floor(y / side_km).astype(np.int64)
    return ix * 4_000_003 + iy


def shown_from_scales(x: np.ndarray, y: np.ndarray, order: np.ndarray, scales: list[float],
                      per_view: int, cells: int = CELLS_ACROSS) -> np.ndarray:
    """Each feature's shown from scale in metres. `order` is the features' indexes, most important first; `scales`
    widest first. From the widest scale to the closest, in each grid square the size of a view (twice the scale
    across), the most important features not yet kept are kept until the square holds per_view; at the closest
    scale, every feature left."""
    n = len(x)
    quota = max(1, round(per_view / cells ** 2))   # each grid square's share of a view, a whole number
    out = np.full(n, scales[-1] if scales else math.inf)
    kept = np.zeros(n, bool)
    place = np.empty(n, np.intp)
    place[order] = np.arange(n, dtype=np.intp)
    for scale in scales[:-1]:
        side = 2.0 * scale / 1000.0 / cells
        keys = square_keys(x, y, side)
        held_keys, held = np.unique(keys[kept], return_counts=True)
        left = order[~kept[order]]   # most important first
        if not len(left):
            break
        k = keys[left]
        by_square = np.argsort(k, kind="stable")   # within a square, still most important first
        sk = k[by_square]
        starts = np.flatnonzero(np.r_[True, sk[1:] != sk[:-1]])
        rank = np.arange(len(sk)) - np.repeat(starts, np.diff(np.r_[starts, len(sk)]))
        already = np.zeros(len(sk), np.int64)
        if len(held_keys):   # those kept at wider scales count towards each square's per_view
            at = np.minimum(np.searchsorted(held_keys, sk), len(held_keys) - 1)
            already = np.where(held_keys[at] == sk, held[at], 0)
        chosen = left[by_square[rank < quota - already]]
        out[chosen] = scale
        kept[chosen] = True
    return out


def in_a_view(x: np.ndarray, y: np.ndarray, shown_m: np.ndarray, scale_m: float, samples: int = VIEW_SAMPLES,
              ) -> tuple[int, int]:
    """How many features shown at a scale a view holds, for the report: views twice the scale across, centred on
    the layer's features, shown or not, where someone looking at the layer is likely to be (up to `samples` of them,
    spread evenly), as (the median, the most) of the counts."""
    keep = shown_m >= scale_m - 1e-6
    if not keep.any():
        return 0, 0
    xs, ys = x[keep], y[keep]
    half = scale_m / 1000.0
    by_x = np.argsort(xs, kind="stable")
    sx, sy = xs[by_x], ys[by_x]
    centres = np.linspace(0, len(x) - 1, min(samples, len(x))).astype(np.intp)
    counts = []
    for cx, cy in zip(x[centres].tolist(), y[centres].tolist()):
        lo, hi = np.searchsorted(sx, cx - half), np.searchsorted(sx, cx + half, side="right")
        counts.append(int((np.abs(sy[lo:hi] - cy) <= half).sum()))
    return int(np.median(counts)), int(max(counts))


def suggested_scale_m(x: np.ndarray, y: np.ndarray, per_view: int, scales: list[float]) -> tuple[float, float]:
    """For a layer whose features cannot be told apart: its density, the 95th percentile of the features in the
    1 km squares that hold any, and the widest of the scales at which a view, twice the scale across, holds about
    per_view at that density. (density per km2, scale in metres)"""
    if not len(x):
        return 0.0, scales[0]
    _k, counts = np.unique(square_keys(x, y, DENSITY_SQUARE_KM), return_counts=True)
    density = float(np.percentile(counts, DENSITY_PERCENTILE)) / DENSITY_SQUARE_KM ** 2
    widest_km = math.sqrt(per_view / density) / 2.0
    fits = [s for s in scales if s / 1000.0 <= widest_km]
    return density, (max(fits) if fits else scales[-1])


# The stage ----------------------------------------------------------------------------------------------------------

def layers_ranked(ctx) -> list[str]:
    """The point and line layers a shown from scale may be given: all but the special lines, such as the
    graticule, which are drawn whatever the scale."""
    return [k for k, layer in ctx.pack.layers.items()
            if layer.geometry in ("point", "line") and dict(layer.shown).get("line_style") != "special"]


def points_and_lengths(geoms, which: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For the features numbered in `which`, in order: a point of each, a place's own or the middle of a line along
    its length, and each line's length in km; read from the shapes a chunk at a time."""
    lon, lat, length = np.zeros(len(which)), np.zeros(len(which)), np.zeros(len(which))
    chunk = features.DiskShapes.CHUNK if isinstance(geoms, features.DiskShapes) else max(1, len(which))
    for at in range(0, len(which), chunk):
        part = which[at:at + chunk]
        if isinstance(geoms, features.DiskShapes):
            shapes = shapely.from_wkb([geoms.blob(int(i)) for i in part])
        else:
            shapes = np.asarray([geoms[int(i)] for i in part], dtype=object)
        lines = shapely.get_type_id(shapes) != 0
        points = np.empty(len(shapes), dtype=object)
        points[~lines] = shapes[~lines]
        if lines.any():
            middle = shapely.line_interpolate_point(shapes[lines], 0.5, normalized=True)
            empty = shapely.is_empty(middle)
            if empty.any():   # a shape the interpolation cannot walk, such as a collection: a point on it
                middle[empty] = shapely.point_on_surface(shapes[lines][empty])
            points[lines] = middle
        lon[at:at + len(part)] = shapely.get_x(points)
        lat[at:at + len(part)] = shapely.get_y(points)
        length[at:at + len(part)] = line_lengths_km(shapes)
    return lon, lat, length


def work_out(records: list[dict], geoms, layers: list[str], per_view: dict[str, int], record: dict,
             scales: list[float], say=print) -> dict:
    """Give each feature of the layers its shown_from_km, in place, and return the report's facts, by layer."""
    by_layer: dict[str, list[int]] = {}
    for i, r in enumerate(records):
        if r.get("layer") in layers:
            by_layer.setdefault(r["layer"], []).append(i)
    report = {}
    for layer in layers:
        which = np.array(by_layer.get(layer, []), dtype=np.intp)
        if not len(which):
            continue
        recs = [records[i] for i in which.tolist()]
        lon, lat, length = points_and_lengths(geoms, which)
        x, y = plane_km(lon, lat)
        entry = record["layers"].get(layer)
        keys = rank_keys(recs, length, entry) if entry else []
        target = per_view.get(layer, 25)
        facts = {"features": len(recs), "per_view": target, "by": list((entry or {}).get("by") or [])}
        if not entry or not told_apart(keys, record["apart_share"]):
            density, scale = suggested_scale_m(x, y, target, scales)
            facts.update({"told_apart": False, "density_per_km2": round(density, 2), "suggested_max_zoom_m":
                          round(scale, 2), "reason": "not in the importance record" if not entry else
                          "its features cannot be told apart"})
            for r in recs:
                r.pop("shown_from_km", None)
            say(f"{layer}: {len(recs):,} features, which the importance record "
                f"{'does not rank' if not entry else 'cannot tell apart'}, so none is given a shown from scale. "
                f"Their density is {density:,.1f} in each square kilometre that holds any (the 95th percentile); "
                f"a view would hold about {target} at scale {words_m(scale)} and closer, the scale range suggested "
                f"for the layer.")
            report[layer] = facts
            continue
        order = importance_order(keys, [r["id"] for r in recs])
        shown = shown_from_scales(x, y, order, scales, target)
        for r, s in zip(recs, shown.tolist()):
            r["shown_from_km"] = stored_km(s)
        at = {}
        for km in REPORT_SCALES_KM:
            m = km * 1000.0
            typical, most = in_a_view(x, y, shown, m)
            at[f"{km:g}"] = {"shown": int((shown >= m - 1e-6).sum()), "typical_in_a_view": typical,
                             "most_in_a_view": most}
        facts.update({"told_apart": True, "at_km": at,
                      "top": [{"id": recs[k]["id"], "name": recs[k].get("name"), "type": recs[k].get("type"),
                               "shown_from_km": recs[k]["shown_from_km"]} for k in order[:5].tolist()]})
        report[layer] = facts
        say(f"{layer}: {len(recs):,} features given a shown from scale. Shown at "
            + ", ".join(f"{k} km: {v['shown']:,} (a view holds {v['typical_in_a_view']}, at most "
                        f"{v['most_in_a_view']})" for k, v in at.items())
            + ".")
    return report


def words_m(metres: float) -> str:
    return f"{metres / 1000:g} kilometres" if metres >= 1000 else f"{metres:g} metres"


def report_lines(report: dict) -> list[str]:
    """The stage's report as plain lines, for a screen reader (DMT-2)."""
    given = [k for k, f in report.items() if f["told_apart"]]
    lines = [f"Shown from scale: {len(given)} of {len(report)} point and line layers given one for each feature."]
    for layer, f in report.items():
        if f["told_apart"]:
            lines.append(f"{layer}: {f['features']:,} features, ranked by {', '.join(f['by'])}, about {f['per_view']} "
                         "in a view. Shown at " + "; ".join(
                             f"{k} kilometres, {v['shown']:,}, a view holding {v['typical_in_a_view']} and at most "
                             f"{v['most_in_a_view']}"
                             for k, v in f["at_km"].items()) + ".")
        else:
            lines.append(f"{layer}: {f['features']:,} features, none given a shown from scale, as {f['reason']}. "
                         f"Density {f['density_per_km2']:,} in a square kilometre (95th percentile); suggested "
                         f"scale range: {words_m(f['suggested_max_zoom_m'])} and closer.")
    return lines


def run(ctx) -> None:
    record = load_record()
    scales = scales_m()
    index = features.read_index(ctx.previous)
    records = index["records"]
    geoms = features.DiskShapes(ctx.previous, index["shapes"])
    layers = layers_ranked(ctx)
    try:
        report = work_out(records, geoms, layers, {k: v.per_view for k, v in ctx.pack.layers.items()}, record,
                          scales, ctx.progress.line)
    finally:
        geoms.close()
    features.save_records(ctx.folder, records, ctx.previous, index["shapes"], ctx.claim)
    if (Path(ctx.previous) / REL_FILE).is_file():   # passed on unchanged for the writing stage
        features.keep_file(Path(ctx.previous) / REL_FILE, ctx.claim(Path(ctx.folder) / REL_FILE))
    lines = report_lines(report)
    ctx.claim(Path(ctx.folder) / REPORT).write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    ctx.claim(Path(ctx.folder) / REPORT_JSON).write_text(
        json.dumps(report, indent=1, ensure_ascii=False, sort_keys=True), encoding="utf-8", newline="\n")
    ctx.progress.line(lines[0] + f" The report is in {REPORT}.")
