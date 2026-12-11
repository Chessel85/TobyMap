"""The map in network mode (P5-T2p; VIS-1): the current junction marked and the chosen link drawn in the highlight
colour, for a sighted helper. On the made-up network town's west test pack."""
from __future__ import annotations

import numpy as np
import pytest

from mapcore.session import MapSession

from tests.mapcore.test_network_mode import TOWN, _link, _on


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def test_outside_network_mode_the_map_has_no_network_marks(town):
    assert town.scene(800, 600)["network"] is None


def test_at_a_junction_it_is_marked_and_the_chosen_link_is_drawn(town):
    k = _link(town, "Beech Road")
    _on(town, k, 0)
    town.run("network.toggle")
    net = town.scene(800, 600)["network"]
    assert net["junction"] is not None
    assert len(net["runs"]) >= 2 and len(net["link"]) >= 4
    assert net["link"].dtype == np.float32 and net["runs"].dtype == np.int32
    # The theme's highlight colours, the same as the item chosen in the Information panel.
    theme = town.theme()
    assert net["style"]["stroke"] == theme["highlight_outline"] and net["style"]["fill"] == theme["highlight_fill"]


def test_choosing_another_link_draws_that_link(town):
    k = _link(town, "Beech Road")
    _on(town, k, 0)
    town.run("network.toggle")
    before = town.scene(800, 600)["network"]["link"].copy()
    town.run("move.east")
    after = town.scene(800, 600)["network"]["link"]
    assert before.shape != after.shape or not np.array_equal(before, after)


def test_part_way_along_the_link_is_drawn_with_no_junction_mark(town):
    k = _link(town, "Beech Road")
    _on(town, k, k.length_m / 2)
    town.run("network.toggle")
    net = town.scene(800, 600)["network"]
    assert net["junction"] is None and len(net["link"]) >= 4


def test_leaving_network_mode_takes_the_marks_away(town):
    k = _link(town, "Beech Road")
    _on(town, k, 0)
    town.run("network.toggle")
    town.run("network.toggle")
    assert town.scene(800, 600)["network"] is None
