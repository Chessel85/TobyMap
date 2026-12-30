"""Network mode on the coast (P5-T13o, P5-T13r; NAV-5; user experience description 5.5, The coast).

The land and the sea are said by the side they are on, from the way you face, the land first. Up goes on along the
coast however sharply it turns, and stops at each tripoint, where a border reaches the coast, said by its two areas,
and at each mouth, said by its river and the sea beside it, never "Junction of coastline". On the England pack, from
near Emsworth: "Where Hampshire and West Sussex meet on the coast. Now West Sussex on the left.", then "Mouth of the
River Lavant, English Channel."

The regional test pack's coast round Lymington is short, ending at the edge of its coverage, so the tripoints and
mouths are made-up junctions of two coast links, as each of the coast network's is.
"""
from __future__ import annotations

import re
from types import SimpleNamespace as NS

import pytest

from mapcore.session import MapSession

LYMINGTON = (50.745, -1.54)
NAMES = {"hants": "Hampshire", "wsx": "West Sussex", "sea": "English Channel"}


def spoken(r):
    said = [a["text"] for a in r.announcements if a["channel"] == "speech"]
    if r.voice is not None and r.voice["text"] not in said:
        said.append(r.voice["text"])
    return " ".join(said)


@pytest.fixture
def coast(test_pack, test_region_pack):
    s = MapSession(packs=[test_pack, test_region_pack],
                   saved_state={"lat": LYMINGTON[0], "lon": LYMINGTON[1], "zoom_m": 1000, "step_m": 100})
    s.start()
    yield s
    s.store.close()


def _enter(s):
    """On the coast nearest Lymington, its land current and the coast chosen, as Enter on a stretch of coast leaves
    you, then N."""
    on = s.store.network.nearest(*LYMINGTON, "coast", within_m=5000.0)
    s._go_to(on.lat, on.lon, None, None)
    s.set_current_feature(on.link.left)
    s._coast_chosen = s._current
    return on, s.run("network.toggle")


def test_entering_on_the_coast_says_the_land_and_the_sea_by_their_sides(coast):
    on, r = _enter(coast)
    land, sea = coast.store.feature(on.link.left).name, coast.store.feature(on.link.right).name
    state = coast.world.network
    assert state.network_type == "coast"
    first, second = (("left", "right") if state.towards_end else ("right", "left"))
    assert re.fullmatch(rf"Network mode, coast\. Facing [a-z-]+\. {land} on the {first}, {sea} on the {second}\. "
                        r"[\d.,]+ \w+ to the end of the coast\.", spoken(r)), spoken(r)


def test_the_end_of_the_coast_is_said_as_such(coast):
    _enter(coast)
    said = spoken(coast.run("move.north"))
    assert re.match(r"Moved [\d.,]+ \w+ to end of the coast\.", said), said


# Tripoints and mouths, on made-up junctions of two coast links --------------------------------------------------

def _link(number, land, sea="sea"):
    return NS(id=NS(pack=0, network_type="coast", number=number), left=land, right=sea, link_class="coast",
              partner=0, one_way=None, name=None, ref=None, kind="coastline")


def _junction(kind, came_land="hants", on_land="wsx", on_bearing=100.0):
    """You arrive going forwards along link 1, whose land is came_land on your left; link 2 goes on, forwards, at
    on_bearing, its land on_land."""
    came_link, on_link = _link(1, came_land), _link(2, on_land)
    came = NS(link=came_link, at_start=False, bearing=270.0)
    on = NS(link=on_link, at_start=True, bearing=on_bearing)
    return NS(kind=kind, ends=(came, on), id=NS(network_type="coast"), lat=50.8, lon=-0.9, water=None,
              main=0, name=None, ref=None), came, on


@pytest.fixture
def named(coast, monkeypatch):
    real = coast.store.feature
    monkeypatch.setattr(coast.store, "feature", lambda i: NS(name=NAMES[i]) if i in NAMES else real(i))
    return coast


def test_a_tripoint_of_the_coast_is_said_by_its_two_areas(named):
    junction, came, on = _junction("tripoint")
    assert named._coast_junction_words(junction, came) == "Where Hampshire and West Sussex meet on the coast"
    assert named._coast_arrived(junction, came, on) \
        == "Where Hampshire and West Sussex meet on the coast. Now West Sussex on the left."
    # Going the other way along the coast, the land is on your right.
    back = NS(link=on.link, at_start=False, bearing=on.bearing)
    assert named._coast_arrived(junction, came, back).endswith("Now West Sussex on the right.")


def test_a_mouth_of_the_coast_is_said_by_its_river_and_the_sea_beside_it(named, monkeypatch):
    junction, came, on = _junction("mouth", on_land="hants")
    monkeypatch.setattr(named, "_coast_mouth_river", lambda j: "the River Lavant")
    assert named._coast_arrived(junction, came, on) == "Mouth of the River Lavant, English Channel."
    monkeypatch.setattr(named, "_coast_mouth_river", lambda j: None)
    assert named._coast_arrived(junction, came, on) == "River mouth, English Channel."


def test_up_goes_on_along_the_coast_however_sharply_it_turns(named):
    """At Langstone Harbour the coast turned more than 30 degrees at a mouth, and Up, with no name to follow, did
    nothing."""
    junction, came, on = _junction("mouth", on_land="hants", on_bearing=250.0)   # back sharply, 20 degrees off
    assert named._coast_on(junction, came) is on


def test_where_the_coast_leads(named, monkeypatch):
    junction, came, on = _junction("tripoint")
    go = NS(junction=junction, by=came.link, forwards=True, distance_m=1900.0)
    assert named._coast_where(go) == "where West Sussex begins"
    mouth, came_m, _on = _junction("mouth", on_land="hants")
    monkeypatch.setattr(named, "_coast_mouth_river", lambda j: "Eastney Lake")
    assert named._coast_where(NS(junction=mouth, by=came_m.link, forwards=True, distance_m=1.0)) \
        == "the mouth of Eastney Lake"
    monkeypatch.setattr(named, "_coast_mouth_river", lambda j: None)
    assert named._coast_where(NS(junction=mouth, by=came_m.link, forwards=True, distance_m=1.0)) == "a river mouth"
    assert named._coast_where(NS(junction=None, by=came.link, forwards=True, distance_m=1.0)) == "the end of the coast"
