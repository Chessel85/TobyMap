"""Network mode on borders (P5-T2l; NAV-5, DP275, DP279; user experience description 5.5).

On the borders test pack, Hampshire's east border from the Hampshire and Wiltshire sample: Hampshire, West Sussex and
Surrey meet at a tripoint, and Hampshire, Surrey and Bracknell Forest at another. You go round the area you chose,
keeping it on the same side; each area is said by the side it is on, from the way you face (P5-T13o); at a tripoint you hear what changes;
a third border is said by the two areas it separates and takes you off round the area on the same side of it. Only
borders of the chosen area's own level make junctions.
"""
from __future__ import annotations

import re

import pytest

from mapcore.session import MapSession

EAST_HAMPSHIRE = {"lat": 51.2, "lon": -0.8, "zoom_m": 5000, "step_m": 1000}
TYPE = "borders-counties"


def spoken(r):
    """What is said, by the screen reader or in the spatial voice, as a link chosen at a junction is (P5-T2j)."""
    said = [a["text"] for a in r.announcements if a["channel"] == "speech"]
    if r.voice is not None and r.voice["text"] not in said:
        said.append(r.voice["text"])
    return said


@pytest.fixture
def borders(test_borders_pack):
    s = MapSession(packs=[test_borders_pack], saved_state=dict(EAST_HAMPSHIRE))
    s.start()
    yield s
    s.store.close()


def _links(s, network_type=TYPE):
    nets, out = s.store.network, {}
    for x, y in s.store.packs[0].network_tiles(network_type):
        rec = nets._record(0, network_type, x, y)
        for number in rec.links.tolist():
            out.setdefault(number, nets.link_near(0, network_type, number, x, y))
    return list(out.values())


def _name(s, identifier):
    return s.store.feature(identifier).name if identifier is not None else None


def _border(s, one, two):
    """The border link between two named areas."""
    return next(k for k in _links(s) if {_name(s, k.left), _name(s, k.right)} == {one, two})


def _hampshire_id(s, link):
    return link.left if _name(s, link.left) == "Hampshire" else link.right


def _enter_by_west_sussex(s):
    """Enter on Hampshire's border with West Sussex, 2 kilometres from its tripoint with Surrey, Hampshire chosen
    as Enter in Bordering leaves it."""
    link = _border(s, "Hampshire", "West Sussex")
    tripoint = s.store.network.junction(link.start)
    from_start = "Surrey" in {_name(s, k) for e in tripoint.ends for k in (e.link.left, e.link.right)}
    along = 2000.0 if from_start else link.length_m - 2000.0
    lat, lon = link.point_at(along)
    s._go_to(lat, lon, None, None)
    s.set_current_feature(_hampshire_id(s, link))
    return s.run("network.toggle")


def test_entering_on_a_border_says_the_area_once_and_each_area_by_its_side(borders):
    """From the way you face, not "on the other side" (P5-T13o): going north towards Surrey, West Sussex is east of
    the border, on your right."""
    r = _enter_by_west_sussex(borders)
    assert spoken(r) == ["Network mode, border of Hampshire. Facing east. West Sussex on the right, Hampshire on the "
                         "left. 2 kilometres to where Surrey begins."]
    state = borders.world.network
    assert state.network_type == TYPE
    assert _name(borders, state.area) == "Hampshire"


def test_at_a_tripoint_you_hear_what_changes_and_up_carries_on_round_the_area(borders):
    _enter_by_west_sussex(borders)
    r = borders.run("move.north")
    assert spoken(r)[0].startswith("Now Surrey on the right.")
    state = borders.world.network
    assert state.at_junction
    chosen = borders.store.network.link(state.chosen.link)
    assert {_name(borders, chosen.left), _name(borders, chosen.right)} == {"Hampshire", "Surrey"}
    assert borders.current_feature.name == "Hampshire"   # the area chosen stays current
    r = borders.run("move.north")
    assert spoken(r)[0].startswith("Now Bracknell Forest on the right.")
    assert borders.current_feature.name == "Hampshire"


def test_the_choices_at_a_tripoint_are_the_borders_of_the_same_level(borders):
    _enter_by_west_sussex(borders)
    borders.run("move.north")
    said = [spoken(borders.run("move.east"))[0] for _ in range(3)]
    assert sum(bool(re.fullmatch(r"Back, West Sussex on the left, the way you came, [\d.]+ (kilo)?metres, to .+\.", t))
               for t in said) == 1
    assert sum(bool(re.fullmatch(r"\w+, Surrey on the right, [\d.]+ kilometres, to where Bracknell Forest "
                                 r"begins\.", t)) for t in said) == 1
    third = [t for t in said if "between" in t]
    assert len(third) == 1 and re.fullmatch(r"\w+, between (Surrey and West Sussex|West Sussex and Surrey), "
                                            r"[\d.]+ kilometres, to where the mapped areas end\.", third[0])
    # Round again after the last: the fourth press is the first again; nothing of another level is offered.
    assert spoken(borders.run("move.east"))[0] == said[0]
    junction = borders.store.network.junction(borders.world.network.junction)
    assert all(e.link.id.network_type == TYPE for e in junction.ends)


def test_a_third_border_takes_you_off_round_the_area_on_the_same_side(borders):
    _enter_by_west_sussex(borders)
    borders.run("move.north")
    for _ in range(3):
        said = spoken(borders.run("move.east"))[0]
        if "between" in said:
            break
    one = re.search(r"between (.+) and ", said).group(1)   # the area it takes you round is said first
    r = borders.run("move.north")
    assert spoken(r)[0].startswith(f"Border of {one}. Now ")
    assert _name(borders, borders.world.network.area) == one
    assert borders.current_feature.name == one


def test_down_goes_back_round_the_same_area_the_other_way(borders):
    _enter_by_west_sussex(borders)
    borders.run("move.north")
    borders.run("move.north")   # on to Bracknell Forest
    r = borders.run("move.south")
    assert spoken(r)[0].startswith("Now West Sussex on the left.")
    assert _name(borders, borders.world.network.area) == "Hampshire"


def test_part_way_along_a_border_and_turning_round(borders):
    borders.run("settings.set", field="network_step_distance", value=True)
    _enter_by_west_sussex(borders)
    r = borders.run("move.north")
    # 1 kilometre on of the 2 to the tripoint: the border's last tripoint behind is at its far end.
    assert re.match(r"Border of Hampshire\. Facing [a-z-]+\. West Sussex on the right, Hampshire on the left\. "
                    r"[\d.]+ kilometres along, 1 kilometre to where Surrey begins\.", spoken(r)[0])
    r = borders.run("move.west")
    # Turned round, the areas change sides.
    assert re.match(r"Border of Hampshire\. Facing [a-z-]+\. West Sussex on the left, Hampshire on the right\. "
                    r"1 kilometre along, [\d.]+ kilometres to where the mapped areas end\.", spoken(r)[0])


def test_a_scratch_journey_round_another_area_puts_back_the_area(borders):
    _enter_by_west_sussex(borders)
    borders.run("move.north")
    for _ in range(3):
        if "between" in spoken(borders.run("move.east"))[0]:
            break
    borders.run("network.scratch_north")
    assert _name(borders, borders.world.network.area) != "Hampshire"
    borders.run("network.scratch_end")
    assert _name(borders, borders.world.network.area) == "Hampshire"
    assert borders.current_feature.name == "Hampshire"
