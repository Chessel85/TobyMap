"""Bridges on the drawn map (P6-T85; VIS-1): every line first, then each bridge again on top, with its deck, two edges
with ticks, and its road."""
from __future__ import annotations

import numpy as np
import pytest

from mapcore.render import bridges, globe
from mapcore.render.drawing import Drawing
from mapcore.session import MapSession

from tests.mapcore.test_network_mode import TOWN, _link


def _drain(steps):
    return Drawing(steps, 800, 600).finish()


class _Nets:
    def __init__(self, found):
        self.found = found

    def sections(self, p, intervals, south, north):
        yield self.found


class _Store:
    def __init__(self, *found):
        self.network = _Nets(list(found))


VIEW = globe.View(lat=0.0, lon=0.0, scale=1.0, up=0.0)
R = 6_371_008.8   # a pixel is a metre at the centre
THEME = {"bridge_deck": "#ffffff", "line": "#000000", "line_width": 1}


def _shape(*points):
    """Points in pixels from the centre, right and up, as (latitude, longitude)."""
    return np.degrees(np.array([(y, x) for x, y in points], float) / R)


def _frame(**lines):
    """A frame with a line for each feature, its points in pixels from the centre, right and up."""
    made = [np.array([(400 + x, 300 - y) for x, y in pts], np.float32) for pts in lines.values()]
    return {"line_coords": np.concatenate(made).ravel(), "line_style": np.zeros(len(made), np.int32),
            "line_runs": np.concatenate([[0], np.cumsum([len(m) for m in made])]).astype(np.int32),
            "line_area": list(lines), "line_styles": [{"stroke": "#000000", "width": 1}]}


def _made(frame, *found):
    return _drain(bridges.bridge_steps(_Store(*found), [0], frame, VIEW, 400, 300, R, 800, 600, [(-1, 1)], -1, 1, THEME))


def _run(out, k):
    a, b = out["line_runs"][k], out["line_runs"][k + 1]
    return out["line_coords"].reshape(-1, 2)[a:b]


def test_a_bridge_is_drawn_after_every_line_as_deck_edges_and_road():
    frame = _frame(road=[(-200, 0), (200, 0)], river=[(0, -200), (0, 200)])
    out = _made(frame, (1, "bridge", "road", _shape((-30, 0), (30, 0))))
    assert out["line_area"] == ["road", "river"] + ["road"] * 4
    deck, edge = 1, 2
    assert out["line_style"].tolist() == [0, 0, deck, edge, edge, 0]
    assert out["line_styles"][deck]["stroke"] == "#ffffff" and out["line_styles"][deck]["cap"] == "flat"
    assert np.allclose(_run(out, 2), [(370, 300), (430, 300)], atol=0.01)
    assert out["line_coords"].dtype == np.float32
    assert out["line_runs"].dtype == out["line_style"].dtype == np.int32


def test_the_ticks_turn_outwards_and_beyond_each_end():
    left, right = bridges.edges(np.array([(0.0, 0.0), (60.0, 0.0)]), half=3, tick=4)
    assert np.allclose(left, [(-4, 7), (0, 3), (60, 3), (64, 7)])
    assert np.allclose(right, [(-4, -7), (0, -3), (60, -3), (64, -7)])


def test_a_road_that_crosses_itself_has_its_bridge_over_itself():
    loop = [(-200, 0), (200, 0), (200, 200), (0, 200), (0, -200)]
    out = _made(_frame(road=loop), (1, "bridge", "road", _shape((-30, 0), (30, 0))))
    assert np.allclose(_run(out, 1), [(370, 300), (430, 300)], atol=0.01)
    assert np.allclose(_run(out, 4), _run(out, 1))   # the road again, on the deck


def test_a_bridge_is_fitted_onto_its_road_as_drawn_even_across_a_pack_tiles_edge():
    frame = _frame(a=[(-200, 0), (0, 0)], b=[(0, 0), (200, 0)])
    frame["line_area"] = ["road", "road"]
    out = _made(frame, (1, "bridge", "road", _shape((-30, 5), (30, 5))))
    assert np.allclose(_run(out, 2)[[0, -1]], [(370, 300), (430, 300)], atol=0.01)


def test_no_bridge_where_its_road_is_not_drawn():
    frame = _frame(road=[(-200, 0), (200, 0)])
    assert _made(frame, (1, "bridge", "motorway", _shape((-30, 0), (30, 0)))) == {}   # its layer is off
    assert _made(frame, (1, "bridge", "road", _shape((-30, 90), (30, 90)))) == {}     # a slip road the map does not draw


def test_a_speck_is_not_drawn_and_a_bridge_stored_twice_is_drawn_once():
    frame = _frame(road=[(-200, 0), (200, 0)])
    assert _made(frame, (1, "bridge", "road", _shape((0, 0), (3, 0)))) == {}
    bridge = (1, "bridge", "road", _shape((-30, 0), (30, 0)))
    assert len(_made(frame, bridge, bridge)["line_area"]) == 5


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def _decks(s) -> int:
    f = s.scene(800, 600)
    kinds = [k for k, st in enumerate(f["line_styles"]) if st.get("cap") == "flat"]
    return int(np.count_nonzero(np.asarray(f["line_style"]) == kinds[0])) if kinds else 0


def test_the_pack_gives_each_bridge_with_its_feature_and_shape(town):
    found = [b for made in town.store.network.sections(0, [(-1.7, -1.3)], 50.7, 50.9) for b in made]
    assert "bridge" in {category for _key, category, _feature, _shape in found}
    assert all(feature and len(shape) >= 2 for _key, _category, feature, shape in found)


def test_bridges_are_drawn_only_when_zoomed_in(town):
    link = _link(town, "Long Road")
    stop = next(s for s in link.stops if s.category == "bridge")
    town.world.lat, town.world.lon = link.point_at(stop.along_m)
    sizes = town.world.zoom_list
    town.world.zoom_index = min(range(len(sizes)), key=lambda i: abs(sizes[i] - 500))
    assert _decks(town) >= 1
    town.world.zoom_index = min(range(len(sizes)), key=lambda i: abs(sizes[i] - 25_000))
    assert _decks(town) == 0
