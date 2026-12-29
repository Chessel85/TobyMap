"""Within lists the lines you are standing on, "On Beech Road", so one can be chosen with Enter and N then enters
network mode on it (the PO, 11 December 2026: a bookmark on a crossing of the A2 left the A2 in neither Within nor
Nearby, so network mode could not be entered there).

A line under describer.ON_LINE_M from where you are is one you are on. It is listed in Within, after the current
feature and before the areas, and left out of Nearby. Being on it does not make it the current feature: Enter on its
item does. On the made-up network town's west test pack.
"""
from __future__ import annotations

import pytest

from mapcore.session import MapSession

from tests.mapcore.test_network_mode import TOWN, _link, spoken


@pytest.fixture
def town(test_network_pack):
    s = MapSession(packs=[test_network_pack], saved_state=dict(TOWN))
    s.start()
    yield s
    s.store.close()


def _stand(s, lat, lon):
    """Arrive as a jump to a bookmark leaves you: no line current."""
    s._go_to(lat, lon, None, None)
    s.areas = s._here()
    s._current = None


def _on_beech_road(s, along_m=80):
    k = _link(s, "Beech Road")
    _stand(s, *k.point_at(along_m))
    return k


def _group(s, gid):
    return next(g for g in s.panel() if g["id"] == gid)


def _labels(s, gid):
    return [i["label"] for i in _group(s, gid)["items"]]


def test_a_line_you_are_on_is_listed_in_within_before_the_areas(town):
    _on_beech_road(town)
    got = _labels(town, "within")
    assert got[0] == "On Beech Road", got
    assert all(", centre " in l for l in got[1:] if not l.startswith("On ")), got


def test_a_line_you_are_on_is_listed_at_a_scale_where_it_is_not_drawn(town):
    """The PO, 11 December 2026: at 1 kilometre, where streets are not drawn, a bookmark on a junction left the
    street out of Within. The lines you are on are not limited by the scale, as the areas you are in are not."""
    _on_beech_road(town)
    town.world.zoom_index = town.world.zoom_list.index(25000)
    assert "streets" not in town.visible.shown_layers(town.world.zoom_m)
    assert _labels(town, "within")[0] == "On Beech Road"


def test_a_line_of_a_layer_switched_off_is_not_listed(town):
    _on_beech_road(town)
    town.run("layers.set", layer="streets", field="on", value=False)
    assert "On Beech Road" not in _labels(town, "within")


def test_a_line_you_are_on_is_not_in_nearby(town):
    _on_beech_road(town)
    assert not any(l.startswith("Beech Road") for l in _labels(town, "nearby"))


def test_being_on_a_line_does_not_make_it_the_current_feature(town):
    _on_beech_road(town)
    _labels(town, "within")
    assert town._current is None
    assert spoken(town.run("network.toggle")) == [spoken(town._not_on_a_line())[0]]


def test_enter_on_the_item_makes_the_line_current_and_n_enters_network_mode(town):
    _on_beech_road(town)
    item = next(i for i in _group(town, "within")["items"] if i["label"] == "On Beech Road")
    town.run("panel.go", item=item["id"], group="within")
    assert town.current_feature.name == "Beech Road"
    town.run("network.toggle")
    assert town.world.network is not None


def test_the_current_line_is_listed_once_as_here(town):
    _on_beech_road(town)
    item = next(i for i in _group(town, "within")["items"] if i["label"] == "On Beech Road")
    town.run("panel.go", item=item["id"], group="within")
    got = _labels(town, "within")
    assert got[0] == "Active, Beech Road, here", got
    assert "On Beech Road" not in got


def test_a_step_off_the_line_takes_it_out_of_within(town):
    k = _on_beech_road(town)
    lat, lon = k.point_at(80)
    _stand(town, lat + 0.0005, lon)   # about 55 metres north
    assert "On Beech Road" not in _labels(town, "within")
