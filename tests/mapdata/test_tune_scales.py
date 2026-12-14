"""mapdata tune-scales: the drawing timed at each scale, layer by layer (P5-T10a, DP246; DMT-5, VIS-1, NFR-1)."""
import json

import pytest

from mapdata.pipeline import tune_scales as ts

KINDS = {"a city", "countryside", "a coast", "a border"}


@pytest.mark.parametrize("pack", ["world", "england", "great-britain", "hampshire-isle-of-wight"])
def test_each_pack_built_today_has_a_city_countryside_a_coast_and_a_border(pack):
    places = ts.load_places(pack)
    assert {p.kind for p in places} == KINDS
    assert all(-90 <= p.lat <= 90 and -180 <= p.lon <= 180 for p in places)


def test_the_scales_run_from_250_metres_to_1000_km_and_are_said_in_metres_below_1_km():
    assert ts.SCALES_KM[0] == 0.25 and ts.SCALES_KM[-1] == 1000.0
    assert [ts.scale_words(k) for k in (0.25, 0.5, 1.0, 2.5, 1000.0)] == ["250 m", "500 m", "1 km", "2.5 km",
                                                                          "1,000 km"]


def test_a_pack_not_in_the_places_file_has_no_places():
    assert ts.load_places("no-such-pack") == []


def test_a_place_of_your_own():
    p = ts.parse_at("50.9, -1.4")
    assert (p.lat, p.lon, p.words()) == (50.9, -1.4, "50.9, -1.4, your place")
    with pytest.raises(ValueError):
        ts.parse_at("fifty")


def _drawing(ms, points=0, markers=0, in_range=None, trimmed=False):
    got = {"core_ms": ms, "paint_ms": 0.0, "ms": ms, "points": points, "markers": markers, "trimmed": trimmed}
    if in_range is not None:
        got["in_range"] = in_range
    return got


def made_up_result():
    """Two scales at one place: streets in range at 2.5 km, out of range and too slow at 25 km; towns marked."""
    return {
        "packs": ["region.pack", "world.pack"], "size": [900, 760], "painted": True, "scales_km": [2.5, 25.0, 250.0],
        "slow_ms": ts.SLOW_MS,
        "layers": {"streets": {"name": "Streets", "geometry": "line", "min_zoom_m": 0.0, "max_zoom_m": 5000},
                   "towns": {"name": "Towns", "geometry": "point", "min_zoom_m": 0.0, "max_zoom_m": None},
                   "lakes": {"name": "Lakes", "geometry": "area", "min_zoom_m": 1000.0, "max_zoom_m": None}},
        "places": [{"name": "Southampton", "kind": "a city", "lat": 50.9, "lon": -1.4, "scales": [
            {"km": 2.5, "first": _drawing(300, 5000, 3), "again": _drawing(100, 5000, 3), "empty": _drawing(20),
             "layers": {"streets": _drawing(220, 5000, 0, True), "towns": _drawing(25, 0, 3, True),
                        "lakes": _drawing(20, 0, 0, True)}, "not_drawn": {}},
            {"km": 25.0, "first": _drawing(900, 9000, 5, trimmed=True), "again": _drawing(300, 9000, 5),
             "empty": _drawing(200),
             "layers": {"streets": _drawing(6200, 90000, 0, False), "towns": _drawing(210, 0, 5, True),
                        "lakes": _drawing(150, 0, 0, True)}, "not_drawn": {}},
            {"km": 250.0, "first": _drawing(400, 9000, 5), "again": _drawing(100, 9000, 5), "empty": _drawing(50),
             "layers": {"towns": _drawing(60, 0, 5, True), "lakes": _drawing(50, 0, 0, True)},
             "not_drawn": {"streets": 25.0}},
        ]}],
    }


def test_the_report_says_each_scale_and_each_layer_in_plain_lines():
    lines = ts.report(made_up_result(), "region")
    assert lines[0] == "Scale timings for region"
    assert "Southampton, a city" in lines
    assert ("Scale 2.5 km: 300 ms, painting 0 ms of it; 100 ms again; 5,000 points and 3 places marked; nothing "
            "shown 20 ms. Took the time: Streets 200 ms, Towns 5 ms.") in lines
    # Each layer's time is its drawing alone less the drawing with nothing shown; a layer that drew nothing is
    # not named; the drawing's limit is said.
    assert ("Scale 25 km: 900 ms, painting 0 ms of it; 300 ms again; 9,000 points and 5 places marked; nothing "
            "shown 200 ms. The drawing's limit left features out. Took the time: Towns 10 ms. Outside their "
            "scale range: Streets 6,000 ms.") in lines
    assert "Layer by layer" in lines
    assert ("Streets (streets), shown now up to 5 km: 2.5 km 200 ms; 25 km 6,000 ms out of range; 250 km not "
            "drawn, over 5 seconds at 25 km.") in lines
    assert "Towns (towns), shown at every scale now: 2.5 km 5 ms; 25 km 10 ms; 250 km 10 ms." in lines
    assert "Lakes (lakes), shown now from 1 km outwards: 2.5 km nothing; 25 km nothing; 250 km nothing." in lines
    for line in lines:
        assert "|" not in line and "\t" not in line   # no tables (DMT-2)


def test_a_pack_is_walked_and_both_files_are_written(test_pack, tmp_path):
    said = []
    place = ts.Place("The test area", "a coast", 51.2, 1.2)
    code = ts.tune_scales(test_pack, [], [place], tmp_path, scales=(2.5, 250.0), paint=False, say=said.append)
    assert code == 0
    name = test_pack.stem
    text = (tmp_path / f"{name} scale timings.txt").read_text(encoding="utf-8").splitlines()
    figures = json.loads((tmp_path / f"{name} scale timings.json").read_text(encoding="utf-8"))
    assert text[:len(ts.report(figures, name))] == ts.report(figures, name)
    assert f"Suggested scale ranges for {name}" in text   # the suggestions follow (P5-T10b)
    assert said[0] == f"Timing the drawing of {name} at 2 scales over 1 places."
    assert figures["painted"] is False and figures["scales_km"] == [2.5, 250.0]
    rows = figures["places"][0]["scales"]
    assert [r["km"] for r in rows] == [2.5, 250.0]
    for row in rows:
        assert set(row["layers"]) | set(row["not_drawn"]) == set(figures["layers"])
        assert row["empty"]["points"] == 0 and row["empty"]["markers"] == 0
        assert row["first"]["points"] == row["again"]["points"]
    # Every layer of the pack is drawn alone, and some draw something here.
    assert "countries" in figures["layers"]
    assert any(ts.drew(v) for row in rows for v in row["layers"].values())
    # A layer whose scale range leaves out 250 km is drawn alone there anyway, and marked out of range.
    for layer_id, info in figures["layers"].items():
        if info["max_zoom_m"] is not None and info["max_zoom_m"] < 250_000:
            assert rows[1]["layers"][layer_id]["in_range"] is False


def test_the_command_line_times_a_pack_file(test_pack, tmp_path, capsys):
    from mapdata.__main__ import main

    code = main(["tune-scales", str(test_pack), "--alone", "--at", "51.2,1.2", "--scales", "25",
                 "--layers", "countries", "--no-paint", "--out", str(tmp_path)])
    assert code == 0
    figures = json.loads((tmp_path / f"{test_pack.stem} scale timings.json").read_text(encoding="utf-8"))
    assert list(figures["layers"]) == ["countries"]
    assert "Countries (countries), shown at every scale now: 25 km" in capsys.readouterr().out


def test_the_command_line_says_how_to_give_a_place(test_pack, capsys):
    from mapdata.__main__ import main

    assert main(["tune-scales", str(test_pack), "--alone", "--at", "here"]) == 2
    assert "such as 50.9,-1.4" in capsys.readouterr().out


# Suggested scale ranges (P5-T10b) -----------------------------------------------------------------------------------

def _row(km, empty, **layers):
    return {"km": km, "first": _drawing(0), "again": _drawing(0), "empty": _drawing(empty),
            "layers": {k: _drawing(empty + v, 10 if v is not None else 0) if v is not None else _drawing(empty)
                       for k, v in layers.items()}, "not_drawn": {}}


def figures_for_suggestions():
    """Two places at five scales. Streets cost 600 ms at 5 km in the city; paths are cheap out to 10 km and drew
    nothing at 25 km; lakes are shown at every scale and cheap; towns were not drawn at 250 km, too slow."""
    city = [_row(1, 10, streets=50, paths=10, lakes=5, towns=5), _row(2.5, 10, streets=200, paths=20, lakes=5,
            towns=5), _row(5, 20, streets=600, paths=100, lakes=5, towns=5),
            _row(10, 30, streets=900, paths=300, lakes=5, towns=5),
            _row(25, 40, streets=2000, paths=None, lakes=5, towns=6000)]
    country = [_row(1, 10, streets=40, paths=10, lakes=5, towns=5), _row(2.5, 10, streets=100, paths=450, lakes=5,
               towns=5), _row(5, 20, streets=300, paths=100, lakes=5, towns=5),
               _row(10, 30, streets=400, paths=100, lakes=5, towns=5),
               _row(25, 40, streets=500, paths=None, lakes=5, towns=100)]
    country[4]["layers"].pop("towns")
    country[4]["not_drawn"]["towns"] = 10.0
    return {"scales_km": [1, 2.5, 5, 10, 25], "places": [
        {"name": "The city", "kind": "a city", "scales": city},
        {"name": "The country", "kind": "countryside", "scales": country}],
        "layers": {"streets": {"name": "Streets", "min_zoom_m": 0.0, "max_zoom_m": 5000},
                   "paths": {"name": "Paths", "min_zoom_m": 0.0, "max_zoom_m": 2500},
                   "lakes": {"name": "Lakes", "min_zoom_m": 0.0, "max_zoom_m": None},
                   "towns": {"name": "Towns", "min_zoom_m": 0.0, "max_zoom_m": 250000}}}


def test_a_layer_slower_than_allowed_in_its_range_is_suggested_a_narrower_one():
    got = {s.layer_id: s for s in ts.suggest(figures_for_suggestions())}
    assert got["streets"].suggested_m == 2500 and got["streets"].now_m == 5000
    assert got["streets"].why == "narrower, as at 5 km it took 600 ms at The city"
    # Not drawn at 25 km, as it was too slow closer in elsewhere, counts as over the time allowed.
    assert got["towns"].suggested_m == 10000
    # Paths and lakes kept within 500 ms in their ranges: no suggestion, and wider is not suggested unless asked.
    assert set(got) == {"streets", "towns"}


def test_wider_is_suggested_only_when_asked_and_only_where_the_layer_drew_something():
    got = {s.layer_id: s for s in ts.suggest(figures_for_suggestions(), widen=True)}
    # Paths kept within 500 ms at 5 and 10 km; they drew nothing at 25 km, so not that far.
    assert got["paths"].suggested_m == 10000
    assert got["paths"].why.startswith("wider, as at 10 km it took 300 ms at The city")
    assert "lakes" not in got   # shown at every scale already


def test_the_time_allowed_can_be_given():
    got = {s.layer_id: s for s in ts.suggest(figures_for_suggestions(), allowed_ms=150)}
    assert got["streets"].suggested_m == 1000
    # Paths took 450 ms at 2.5 km, the second scale in their range.
    assert got["paths"].suggested_m == 1000
    got = {s.layer_id: s for s in ts.suggest(figures_for_suggestions(), allowed_ms=30)}
    assert got["streets"].suggested_m is None and got["streets"].why.startswith("over the time allowed even at")


def test_the_suggestions_are_plain_lines_and_say_how_to_accept():
    lines = ts.suggestion_lines(ts.suggest(figures_for_suggestions()), "region", 500, False)
    assert lines[0] == "Suggested scale ranges for region"
    assert ("Streets (streets): shown now up to 5 km; suggested up to 2.5 km. Narrower, as at 5 km it took 600 ms "
            "at The city.") in lines
    assert "python -m mapdata tune-scales region --accept" in lines[-1]
    for line in lines:
        assert "|" not in line and "\t" not in line


@pytest.fixture
def config(tmp_path):
    """A copy of the settings files, to accept into."""
    import shutil

    from mapdata.paths import CONFIG_DIR

    shutil.copytree(CONFIG_DIR, tmp_path / "config")
    return tmp_path / "config"


def _suggestion(layer_id, now, to):
    return ts.Suggestion(layer_id, layer_id, now, to, "narrower")


def test_accepting_writes_the_pack_s_own_scale_ranges_and_the_build_uses_them(config):
    from mapdata.pipeline.settings import load_pack

    before = load_pack("hampshire-isle-of-wight", config)
    path = config / "packs" / "hampshire-isle-of-wight.yaml"
    text = path.read_text(encoding="utf-8")
    suggestions = [_suggestion("streets", 5000, 2500.0), _suggestion("paths", 2500, 1000.0)]
    said = ts.accept("hampshire-isle-of-wight", suggestions, {"streets"}, config, today="14 December 2026")
    assert said[0] == "Written into hampshire-isle-of-wight.yaml:"
    after = load_pack("hampshire-isle-of-wight", config)
    assert dict(after.layers["streets"].shown)["max_zoom_m"] == 2500
    assert dict(after.layers["paths"].shown)["max_zoom_m"] == 2500   # not chosen, so not changed
    new = path.read_text(encoding="utf-8")
    assert ("  streets: {max_zoom_m: 2500}   # region: accepted 14 December 2026; the layer file's is up to 5 km"
            in new.splitlines())
    # Only the block is added, before the stages; the rest of the file is as it was.
    assert [l for l in new.splitlines() if "region: accepted" not in l and "scale_ranges" not in l.lower()
            and "Scale ranges accepted" not in l and "go back to the layer file" not in l] == text.splitlines()
    # Accepting again keeps the earlier one and adds the next; going back to the layer file's range removes it.
    ts.accept("hampshire-isle-of-wight", [_suggestion("paths", 2500, 1000.0)], None, config)
    assert dict(load_pack("hampshire-isle-of-wight", config).layers["streets"].shown)["max_zoom_m"] == 2500
    assert "14 December 2026" in path.read_text(encoding="utf-8")
    ts.accept("hampshire-isle-of-wight", [_suggestion("streets", 2500, 5000.0),
                                          _suggestion("paths", 1000, 2500.0)], None, config)
    assert path.read_text(encoding="utf-8") == text
    assert load_pack("hampshire-isle-of-wight", config).layers == before.layers


def test_accepting_a_layer_with_no_suggestion_changes_nothing(config):
    path = config / "packs" / "hampshire-isle-of-wight.yaml"
    text = path.read_text(encoding="utf-8")
    said = ts.accept("hampshire-isle-of-wight", [_suggestion("streets", 5000, 2500.0)], {"roads"}, config)
    assert said[0].startswith("No suggestion to accept for roads") and path.read_text(encoding="utf-8") == text


def test_a_pack_s_own_scale_range_is_checked(config):
    from mapdata.pipeline.errors import BuildStopped
    from mapdata.pipeline.settings import load_pack

    path = config / "packs" / "hampshire-isle-of-wight.yaml"
    text = path.read_text(encoding="utf-8")
    for bad, words in [("  no-such-layer: {max_zoom_m: 10}", "names the layer no-such-layer"),
                       ("  streets: {max_zoom: 10}", "something other than min_zoom_m"),
                       ("  streets: {min_zoom_m: 9000, max_zoom_m: 10}", "min_zoom_m larger than max_zoom_m")]:
        path.write_text(text.replace("stages:", f"scale_ranges:\n{bad}\nstages:", 1), encoding="utf-8")
        with pytest.raises(BuildStopped, match=words):
            load_pack("hampshire-isle-of-wight", config)


def test_accepting_a_scale_range_builds_only_the_shown_from_and_write_stages_again(config):
    from mapdata.pipeline.build import fingerprint
    from mapdata.pipeline.settings import load_pack

    before = load_pack("hampshire-isle-of-wight", config)
    ts.accept("hampshire-isle-of-wight", [_suggestion("streets", 5000, 2500.0)], None, config)
    after = load_pack("hampshire-isle-of-wight", config)
    prints = {k: "same" for k in before.sources}
    changed = [st["stage"] for st in before.stages
               if fingerprint(before, st, "", prints) != fingerprint(after, st, "", prints)]
    assert changed == ["shown-from", "write"]
