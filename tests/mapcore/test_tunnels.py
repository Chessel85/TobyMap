"""Tunnels and culverts on the drawn map (P6-T86; VIS-1, DP340): a tunnel is dashes with a bracket at each mouth, a
short culvert a gap in the stream, a long one drawn as a tunnel is."""
from __future__ import annotations

import numpy as np

from mapcore.render import tunnels

from tests.mapcore.test_bridges import _frame, _made, _run, _shape

MOUTH = 2   # the style of a bracket: the frame's one style, the bridges' deck, then the thin flat line


def _drawn(out, feature):
    """A feature's runs but the brackets, as (from, to) across the map, in pixels right of the centre."""
    return [(round(float(_run(out, k)[0, 0]) - 400, 1), round(float(_run(out, k)[-1, 0]) - 400, 1))
            for k, f in enumerate(out["line_area"]) if f == feature and out["line_style"][k] != MOUTH]


def _brackets(out):
    return [_run(out, k) for k, s in enumerate(out["line_style"].tolist()) if s == MOUTH]


def _tunnel(feature, a, b, key=1, category="tunnel"):
    return (key, category, feature, _shape((a, 0), (b, 0)))


def test_a_tunnel_is_dashed_with_a_bracket_at_each_mouth_and_what_goes_over_is_whole():
    out = _made(_frame(rail=[(-200, 0), (200, 0)], road=[(0, -200), (0, 200)]), _tunnel("rail", -20, 20))
    assert _drawn(out, "rail") == [(-200, -20), (-18, -12), (-8, -2), (2, 8), (12, 18), (20, 200)]
    assert out["line_area"].count("road") == 1
    road = out["line_area"].index("road")
    assert np.allclose(_run(out, road), [(400, 500), (400, 100)])
    dash = out["line_styles"][out["line_style"][1]]
    assert dash == {"stroke": "#000000", "width": 1, "cap": "flat"}
    left, right = _brackets(out)
    assert np.allclose(sorted(left[:, 0]), [376.5, 376.5, 380, 380], atol=0.05)    # its arms along the open line
    assert np.allclose(sorted(right[:, 0]), [420, 420, 423.5, 423.5], atol=0.05)
    assert out["line_coords"].dtype == np.float32
    assert out["line_runs"].dtype == out["line_style"].dtype == np.int32
    assert out["line_runs"][-1] * 2 == len(out["line_coords"])


def test_a_short_culvert_is_a_gap_and_a_long_one_is_dashed():
    frame = _frame(stream=[(-200, 0), (200, 0)])
    out = _made(frame, _tunnel("stream", -10, 10, category="culvert"))
    assert _drawn(out, "stream") == [(-200, -10), (10, 200)] and not _brackets(out)
    out = _made(frame, _tunnel("stream", -30, 30, category="culvert"))
    assert len(_drawn(out, "stream")) == 8 and len(_brackets(out)) == 2


def test_a_long_culvert_that_becomes_a_tunnel_is_one_run_of_dashes():
    out = _made(_frame(stream=[(-200, 0), (200, 0)]), _tunnel("stream", -60, 0, category="culvert"), _tunnel("stream", 0, 60, key=2))
    assert len(_drawn(out, "stream")) == 14 and len(_brackets(out)) == 2


def test_tunnels_that_meet_are_one_with_no_mouth_between():
    frame = _frame(a=[(-200, 0), (0, 0)], b=[(0, 0), (200, 0)])
    two = _made(frame, _tunnel("a", -100, 0), _tunnel("b", 0, 100, key=2))   # one line carrying on as another
    assert len(_brackets(two)) == 2
    frame["line_area"] = ["rail", "rail"]
    one = _made(frame, _tunnel("rail", -100, 0), _tunnel("rail", 0, 100, key=2))   # split at a junction
    assert len(_brackets(one)) == 2
    assert _drawn(one, "rail")[0] == (-200, -100) and len(_drawn(one, "rail")) == 22


def test_twin_tunnels_side_by_side_keep_all_their_mouths():
    frame = _frame(up=[(-200, 0), (200, 0)], down=[(-200, 6), (200, 6)])
    out = _made(frame, _tunnel("up", -50, 50), (2, "tunnel", "down", _shape((-50, 6), (50, 6))))
    assert len(_brackets(out)) == 4


def test_a_tunnel_longer_than_the_map_is_dashed_all_across_it():
    """Its line is cut where the frame ends, so its own ends are nowhere on the line as drawn."""
    edge = float(np.radians(1) * 6_371_008.8)   # the frame is cut at 1 degree
    out = _made(_frame(rail=[(-edge, 0), (200, 0)]), _tunnel("rail", -2 * edge, 100))
    drawn = _drawn(out, "rail")
    assert drawn[-1] == (100, 200) and len(drawn) > 1000
    assert len([b for b in _brackets(out) if (b[:, 0] > 0).any()]) == 1


def test_a_line_not_drawn_or_a_speck_changes_nothing():
    frame = _frame(rail=[(-200, 0), (200, 0)])
    assert _made(frame, _tunnel("tram", -50, 50)) == {}
    assert _made(frame, _tunnel("rail", 0, 3)) == {}
    assert _made(frame, (1, "tunnel", "rail", _shape((-50, 90), (50, 90)))) == {}


def test_a_stream_that_is_all_culvert_is_not_drawn():
    out = _made(_frame(stream=[(-10, 0), (10, 0)]), _tunnel("stream", -10, 10, category="culvert"))
    assert out["line_area"] == [] and out["line_runs"].tolist() == [0] and len(out["line_coords"]) == 0


def test_the_lines_under_the_outlines_are_still_told_apart():
    """A river is drawn under the areas' outlines, a road over them: lines_under says how many runs are under."""
    frame = _frame(river=[(-200, 0), (200, 0)], other=[(-200, 50), (200, 50)], road=[(0, -200), (0, 200)])
    frame["lines_under"] = 2
    out = _made(frame, _tunnel("river", -10, 10, category="culvert"))
    assert out["line_area"] == ["river", "river", "other", "road"] and out["lines_under"] == 3


def test_a_bridge_over_a_tunnel_is_drawn_after_it():
    frame = _frame(rail=[(-200, 0), (200, 0)], road=[(0, -200), (0, 200)])
    out = _made(frame, _tunnel("rail", -50, 50), (2, "bridge", "road", _shape((0, -20), (0, 20))))
    assert out["line_area"][-4:] == ["road"] * 4
    assert out["line_styles"][out["line_style"][-4]]["stroke"] == "#ffffff"   # its deck
    assert len(out["line_runs"]) == len(out["line_style"]) + 1 == len(out["line_area"]) + 1


def test_dashes_fill_a_tunnel_of_any_length():
    for long in (5, 17, 60.5):
        made = tunnels.dashes(0, long)
        assert 0 < made[0][0] and made[-1][1] < long
        assert np.isclose(made[0][0], long - made[-1][1])
