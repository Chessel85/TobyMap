"""The setting Network mode directions (P5-T2f; NAV-5, ANN-5, DP276, DP277; user experience description 5.5).

Absolute gives each link's bearing in the Directions format, after its name; relative gives it in the Directions
format measured from the way you faced on arrival, or in Words, which is only for network mode and chosen at first.

On the made-up network town's junction of Ash, Beech and Cedar Road, entered along Beech Road, so the way you faced
on arrival is Beech Road's 45 degrees; Cedar Road leaves at 135 and Ash Road at 270.
"""
from __future__ import annotations

import pytest

from mapcore import settings as settings_mod
from mapcore.geo import formats

from tests.mapcore.test_network_choices import _at_ash_beech_cedar, town  # noqa: F401 (the fixture)
from tests.mapcore.test_network_mode import spoken


@pytest.mark.parametrize("relative, key", [
    (0, "ahead"), (15, "ahead"), (345, "ahead"), (15.5, "slightly_right"), (60, "slightly_right"),
    (61, "right"), (120, "right"), (121, "sharply_right"), (165, "sharply_right"), (166, "back"), (180, "back"),
    (194, "back"), (195, "sharply_left"), (239, "sharply_left"), (240, "left"), (299, "left"),
    (300, "slightly_left"), (344, "slightly_left"), (-30, "slightly_left")])
def test_the_direction_words_by_angle(relative, key):
    """Ahead within 15 degrees either side, slightly to 60, left or right to 120, sharply to 165, back beyond
    (DP277); a bearing on a boundary takes the smaller turn."""
    assert formats.turn_word(relative) == key


def test_the_setting_is_in_the_units_tab_with_words_at_first():
    field = settings_mod.fields()["network_directions"]
    assert field["label"] == "Network mode directions"
    assert [c[0] for c in field["choices"]] == ["absolute", "relative", "words"]
    assert field["default"] == "words"


def test_words_are_said_first_and_measured_from_the_arrival(town):
    """After turning to Cedar Road, Ash Road is still sharply left of the way you faced on arrival (DP276), not
    sharply right of the way you face now."""
    _at_ash_beech_cedar(town)
    assert spoken(town.run("move.east")) == ["Right, Cedar Road, 280 metres, to a dead end."]
    assert town.world.heading == pytest.approx(135, abs=1)
    assert spoken(town.run("move.east")) == ["Sharply left, Ash Road, 250 metres, to a dead end."]


def test_absolute_gives_the_bearing_after_the_name(town):
    town.run("settings.set", field="network_directions", value="absolute")
    _at_ash_beech_cedar(town)
    assert spoken(town.run("move.east")) == ["Cedar Road, south-east, 280 metres, to a dead end."]
    town.run("settings.set", field="bearing", value="exact")
    assert spoken(town.run("move.east"))[0].startswith("Ash Road, 270 degrees, ")


def test_relative_uses_the_directions_format_from_the_arrival(town):
    town.run("settings.set", field="network_directions", value="relative")
    town.run("settings.set", field="bearing", value="clock")
    _at_ash_beech_cedar(town)
    assert spoken(town.run("move.east")) == ["At your 3 o'clock, Cedar Road, 280 metres, to a dead end."]
    assert spoken(town.run("move.east"))[0].startswith("At your 8 o'clock, Ash Road, ")   # 225 from the arrival
