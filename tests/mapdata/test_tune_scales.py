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
    assert text == ts.report(figures, name)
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
