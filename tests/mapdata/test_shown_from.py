"""The shown-from stage (P4-T17bh, DP237): each point and line given the widest scale at which it is shown, so a
view holds about per_view features of one layer."""
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import shapely

from mapdata.pipeline import features
from mapdata.pipeline.errors import BuildStopped
from mapdata.pipeline.report import shown_from_section
from mapdata.pipeline.settings import Layer, load_layers
from mapdata.stages import shown_from as sf

SCALES = [100_000.0, 50_000.0, 25_000.0, 10_000.0, 5_000.0, 2_500.0, 1_000.0]


def uniform(n, side_km, seed=1):
    rng = np.random.default_rng(seed)
    return rng.uniform(0, side_km, n), rng.uniform(0, side_km, n)


def views_hold(x, y, shown_m, scale_m, centres=200):
    """Features shown at a scale in square views twice the scale across, centred on the grid of `centres`."""
    half = scale_m / 1000.0
    keep = shown_m >= scale_m - 1e-6
    out = []
    for cx in np.linspace(half, x.max() - half, int(centres ** 0.5)):
        for cy in np.linspace(half, y.max() - half, int(centres ** 0.5)):
            out.append(int((keep & (np.abs(x - cx) <= half) & (np.abs(y - cy) <= half)).sum()))
    return out


# The thinning -------------------------------------------------------------------------------------------------------

def test_a_view_holds_about_per_view_features_at_every_scale():
    x, y = uniform(50_000, 100.0)   # 5 in each square kilometre: even a view at 2.5 km holds 125 in all
    order = np.arange(len(x), dtype=np.intp)   # made-up importance: the first most important
    shown = sf.shown_from_scales(x, y, order, SCALES, 25)
    for scale in SCALES[1:-1]:
        held = views_hold(x, y, shown, scale)
        assert 15 <= np.median(held) <= 40, (scale, np.median(held))


def test_the_most_important_are_shown_from_the_widest_scale_and_every_feature_at_the_closest():
    x, y = uniform(5_000, 50.0)
    rng = np.random.default_rng(2)
    order = rng.permutation(len(x)).astype(np.intp)
    shown = sf.shown_from_scales(x, y, order, SCALES, 25)
    assert shown[order[0]] == SCALES[0]
    assert set(np.unique(shown)) <= set(SCALES)
    assert (shown >= SCALES[-1]).all()   # all shown at the closest scale


def test_in_a_crowd_the_more_important_is_shown_from_a_wider_scale():
    x, y = uniform(2_000, 10.0)
    order = np.arange(len(x), dtype=np.intp)
    shown = sf.shown_from_scales(x, y, order, SCALES, 25)
    assert shown[:25].min() >= np.median(shown[1000:])


def test_a_scale_is_stored_rounded_up_to_a_whole_metre():
    assert sf.stored_km(25_000.0) == 25.0
    assert sf.stored_km(91.44) == 0.092   # 100 yards
    assert sf.stored_km(16_093.44) == 16.094   # 10 miles


def test_the_scales_are_the_applications_metric_and_imperial_widest_first():
    scales = sf.scales_m()
    assert scales == sorted(scales, reverse=True)
    assert {25_000.0, 2_500.0, 100.0, 16_093.44, 91.44} <= set(scales)


# The ranking --------------------------------------------------------------------------------------------------------

def test_a_name_of_its_own_is_not_its_types_words_or_unnamed():
    assert sf.has_own_name({"name": "Kings Worthy", "type": "village"})
    assert not sf.has_own_name({"name": "Bench", "type": "bench"})
    assert not sf.has_own_name({"name": "Unnamed stream", "type": "stream"})
    assert not sf.has_own_name({"type": "bench"})


def test_places_rank_by_type_then_population():
    entry = {"by": ["type", "population"], "types": ["village", "hamlet"]}
    records = [{"id": "a", "type": "hamlet", "population": 900}, {"id": "b", "type": "village", "population": 10},
               {"id": "c", "type": "village", "facts": {"population": {"value": 5000}}}, {"id": "d", "type": "farm"}]
    keys = sf.rank_keys(records, np.zeros(4), entry)
    assert sf.importance_order(keys, [r["id"] for r in records]).tolist() == [2, 1, 0, 3]


def test_lines_rank_by_class_then_length():
    lines = [shapely.LineString([(0, 50), (0.01, 50)]), shapely.LineString([(0, 50), (0.1, 50)]),
             shapely.MultiLineString([[(0, 50), (0.2, 50)], [(1, 50), (1.2, 50)]])]
    lengths = sf.line_lengths_km(lines)
    assert lengths[1] == pytest.approx(7.15, abs=0.05) and lengths[2] == pytest.approx(4 * lengths[1], rel=1e-3)
    records = [{"id": "a", "type": "primary road"}, {"id": "b", "type": "secondary road"},
               {"id": "c", "type": "secondary road"}]
    keys = sf.rank_keys(records, lengths, {"by": ["type", "length"], "types": ["primary road", "secondary road"]})
    assert sf.importance_order(keys, ["a", "b", "c"]).tolist() == [0, 2, 1]


def test_features_all_equal_cannot_be_told_apart():
    keys = [np.ones(100)]
    assert not sf.told_apart(keys, 0.9)
    keys = [np.r_[np.zeros(50), np.ones(50)]]
    assert sf.told_apart(keys, 0.9)


def test_for_a_layer_of_equals_a_scale_range_is_suggested_from_its_density():
    # 25 features in each square kilometre: a view of 1 km across, Scale 500 metres, holds about 25.
    x = np.repeat(np.arange(10) + 0.5, 25)
    y = np.full(len(x), 0.5)
    density, scale = sf.suggested_scale_m(x, y, 25, SCALES + [500.0, 250.0, 100.0])
    assert density == 25.0 and scale == 500.0


# The stage ----------------------------------------------------------------------------------------------------------

def made_up_ctx(tmp_path, records, geoms):
    previous, folder = tmp_path / "previous", tmp_path / "shown-from"
    previous.mkdir()
    folder.mkdir()
    features.save(previous, records, geoms)
    (previous / sf.REL_FILE).write_text('{"0": {"in": ["x"]}}', encoding="utf-8")
    layers = {"villages": Layer("villages", "Villages", 8, "land", (("geometry", "point"),), "regional", "", 8),
              "street-furniture": Layer("street-furniture", "Furniture", 8, "land", (("geometry", "point"),)),
              "graticule": Layer("graticule", "Graticule", 8, "land", (("geometry", "line"),
                                                                        ("line_style", "special"))),
              "counties": Layer("counties", "Counties", 6, "land", (("geometry", "area"),))}
    lines = []
    progress = SimpleNamespace(line=lines.append, log=lines.append)
    ctx = SimpleNamespace(previous=previous, folder=folder, pack=SimpleNamespace(layers=layers), progress=progress,
                          claim=lambda p: p, settings={})
    return ctx, lines


def test_the_stage_gives_each_ranked_feature_its_scale_and_passes_the_rest_through(tmp_path):
    records = [{"id": "county", "layer": "counties", "name": "Shire", "type": "county"},
               {"id": "big", "layer": "villages", "name": "Bigton", "type": "village", "population": 900},
               {"id": "mid", "layer": "villages", "name": "Midham", "type": "village", "population": 100},
               {"id": "small", "layer": "villages", "name": "Smallcombe", "type": "hamlet"},
               {"id": "b1", "layer": "street-furniture", "name": "Bench", "type": "bench"},
               {"id": "b2", "layer": "street-furniture", "name": "Bench", "type": "bench"},
               {"id": "equator", "layer": "graticule", "name": "Equator", "type": "equator"}]
    geoms = [shapely.box(-1.4, 50.9, -1.2, 51.1), shapely.Point(-1.3, 51.0), shapely.Point(-1.3001, 51.0),
             shapely.Point(-1.3002, 51.0), shapely.Point(-1.3, 51.0), shapely.Point(-1.3, 51.0001),
             shapely.LineString([(-180, 0), (180, 0)])]
    ctx, lines = made_up_ctx(tmp_path, records, geoms)
    sf.run(ctx)
    got = {r["id"]: r.get("shown_from_km") for r in features.load_records(ctx.folder)}
    widest, closest = sf.stored_km(sf.scales_m()[0]), sf.stored_km(sf.scales_m()[-1])
    # per_view 8, two in each quarter of a view: Bigton and Midham from the widest scale; Smallcombe, metres from
    # them, only once the grid squares are a few hundred metres across.
    assert got["big"] == got["mid"] == widest and closest <= got["small"] < 1.0
    # Benches cannot be told apart, and areas and the special lines get none.
    assert got["b1"] is got["b2"] is got["county"] is got["equator"] is None
    assert (ctx.folder / "shapes.wkb").read_bytes() == (ctx.previous / "shapes.wkb").read_bytes()
    assert (ctx.folder / sf.REL_FILE).read_text(encoding="utf-8") == '{"0": {"in": ["x"]}}'
    report = json.loads((ctx.folder / sf.REPORT_JSON).read_text(encoding="utf-8"))
    assert report["villages"]["told_apart"] and not report["street-furniture"]["told_apart"]
    assert "suggested_max_zoom_m" in report["street-furniture"]
    text = (ctx.folder / sf.REPORT).read_text(encoding="utf-8")
    assert text.startswith("Shown from scale: 1 of 2 point and line layers given one for each feature.")
    assert any("Shown from scale" in line for line in lines)


def test_the_quality_report_section_lists_each_layer(tmp_path):
    records = [{"id": f"v{k}", "layer": "villages", "name": f"V{k}", "type": "village", "population": k}
               for k in range(10)]
    geoms = [shapely.Point(-1.3 + k * 0.01, 51.0) for k in range(10)]
    ctx, _lines = made_up_ctx(tmp_path, records, geoms)
    sf.run(ctx)
    got = json.loads((ctx.folder / sf.REPORT_JSON).read_text(encoding="utf-8"))
    head, lines, rows = shown_from_section(got, "x.csv")
    assert head == "Shown from scale: given in 1 of 1 point and line layer."
    assert lines[1].startswith("villages: 10 features. Shown at 2.5 km: ")
    assert rows[0]["layer"] == "villages" and rows[0]["shown from scale given"] == "yes"
    head, lines, rows = shown_from_section(None, "x.csv")
    assert "Not recorded" in head and rows == []


# The setting in the layer files -------------------------------------------------------------------------------------

def test_per_view_is_25_from_base_and_a_layer_may_give_its_own(tmp_path):
    layers = load_layers(["base", "regional"])
    assert {layer.per_view for layer in layers.values()} == {25}
    (tmp_path / "layers").mkdir()
    (tmp_path / "layers" / "a.yaml").write_text(
        "per_view: 10\nlayers:\n  - {id: x, name: X, rank: 8, kind: land, geometry: point}\n"
        "  - {id: y, name: Y, rank: 8, kind: land, geometry: point, per_view: 40}\n", encoding="utf-8")
    (tmp_path / "layers" / "b.yaml").write_text(
        "layers:\n  - {id: z, name: Z, rank: 8, kind: land, geometry: point}\n", encoding="utf-8")
    got = load_layers(["a", "b"], tmp_path)
    assert (got["x"].per_view, got["y"].per_view, got["z"].per_view) == (10, 40, 10)
    (tmp_path / "layers" / "c.yaml").write_text(
        "layers:\n  - {id: w, name: W, rank: 8, kind: land, per_view: 0}\n", encoding="utf-8")
    with pytest.raises(BuildStopped, match="per_view"):
        load_layers(["c"], tmp_path)


def test_the_importance_record_names_only_known_measures_and_layers_of_the_layer_files(tmp_path):
    record = sf.load_record()
    known = load_layers(["base", "regional"])
    assert set(record["layers"]) <= set(known)
    bad = tmp_path / "importance.yaml"
    bad.write_text("layers:\n  towns: {by: [fame]}\n", encoding="utf-8")
    with pytest.raises(BuildStopped, match="fame"):
        sf.load_record(bad)


def test_the_stage_comes_just_before_the_writing_stage_in_each_real_pack():
    from mapdata.pipeline.settings import load_pack

    for name in ("world", "england", "great-britain", "hampshire-isle-of-wight", "trial-western-europe"):
        kinds = [st["stage"] for st in load_pack(name).stages]
        # Only the named-centres stage comes between (P6-T13): it adds no feature and moves no point or line.
        assert kinds[kinds.index("write") - 2:kinds.index("write")] == ["shown-from", "named-centres"], name
